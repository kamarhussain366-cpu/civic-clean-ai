"""
Module 7 - Segregation Compliance Model Training Script
======================================================
Architecture:
  - MobileNetV2 pretrained on ImageNet (224x224x3)
  - Data folders expected: data/segregation/{train,val,test}/{mixed,segregated}
    (Keras flow_from_directory alphabetical: mixed=0, segregated=1 -> output = P(segregated))
  - In-model data augmentation: RandomFlip, RandomRotation(0.08), RandomZoom(0.15),
    RandomContrast(0.2), RandomBrightness(0.2)
  - mobilenet_v2.preprocess_input inside the model
  - GlobalAveragePooling2D -> Dropout(0.3) -> Dense(1, activation='sigmoid')

Training Strategy:
  - Split dataset by SCENE (not random image shuffle) to prevent data leakage.
  - Phase 1: Freeze base model, train head with Adam(lr=1e-3), up to 10 epochs with EarlyStopping(patience=4).
  - Phase 2: Fine-tune last 30 layers with Adam(lr=1e-5), up to 10 epochs.
  - Evaluation: Accuracy, Precision, Recall, F1-score, and Confusion Matrix on test set.
  - Saves final model to: backend/ml_training/model/segregation_mobilenetv2.keras
"""

import os
import sys
import numpy as np

try:
    import tensorflow as tf
    from tensorflow.keras import layers, models, optimizers, callbacks
    from tensorflow.keras.applications import MobileNetV2
    from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
    from sklearn.metrics import classification_report, confusion_matrix
except ImportError as err:
    print(f"Missing dependency for training: {err}")
    print("Install required libraries: pip install tensorflow scikit-learn")
    sys.exit(0)

IMG_SIZE = (224, 224)
BATCH_SIZE = 32
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data", "segregation")
MODEL_SAVE_PATH = os.path.join(BASE_DIR, "model", "segregation_mobilenetv2.keras")


def build_segregation_model():
    """Builds MobileNetV2 with internal augmentation and preprocessing."""
    inputs = layers.Input(shape=(224, 224, 3), name="input_image")

    # In-model data augmentation (active only during training)
    x = layers.RandomFlip("horizontal_and_vertical", name="aug_flip")(inputs)
    x = layers.RandomRotation(0.08, name="aug_rotation")(x)
    x = layers.RandomZoom(0.15, name="aug_zoom")(x)
    x = layers.RandomContrast(0.2, name="aug_contrast")(x)
    x = layers.RandomBrightness(0.2, name="aug_brightness")(x)

    # In-model MobileNetV2 preprocessing
    x = preprocess_input(x)

    # Base MobileNetV2 with ImageNet weights
    base_model = MobileNetV2(
        input_shape=(224, 224, 3),
        include_top=False,
        weights="imagenet"
    )
    base_model.trainable = False  # Freeze for Phase 1

    x = base_model(x, training=False)
    x = layers.GlobalAveragePooling2D(name="global_avg_pool")(x)
    x = layers.Dropout(0.3, name="dropout_head")(x)
    outputs = layers.Dense(1, activation="sigmoid", name="p_segregated")(x)

    model = models.Model(inputs=inputs, outputs=outputs, name="Segregation_MobileNetV2")
    return model, base_model


def main():
    train_dir = os.path.join(DATA_DIR, "train")
    val_dir = os.path.join(DATA_DIR, "val")
    test_dir = os.path.join(DATA_DIR, "test")

    if not os.path.exists(train_dir):
        print(f"Dataset path not found at {train_dir}.")
        print("Please prepare data organized by scene into:")
        print("  - data/segregation/train/{mixed, segregated}")
        print("  - data/segregation/val/{mixed, segregated}")
        print("  - data/segregation/test/{mixed, segregated}")
        return

    print("Loading datasets (alphabetical: mixed=0, segregated=1)...")
    train_ds = tf.keras.utils.image_dataset_from_directory(
        train_dir,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        label_mode="binary"
    )
    val_ds = tf.keras.utils.image_dataset_from_directory(
        val_dir,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        label_mode="binary"
    )
    test_ds = tf.keras.utils.image_dataset_from_directory(
        test_dir,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        label_mode="binary",
        shuffle=False
    )

    AUTOTUNE = tf.data.AUTOTUNE
    train_ds = train_ds.prefetch(buffer_size=AUTOTUNE)
    val_ds = val_ds.prefetch(buffer_size=AUTOTUNE)
    test_ds = test_ds.prefetch(buffer_size=AUTOTUNE)

    print("Building model architecture...")
    model, base_model = build_segregation_model()
    model.summary()

    metrics = [
        "accuracy",
        tf.keras.metrics.Precision(name="precision"),
        tf.keras.metrics.Recall(name="recall")
    ]

    # =========================================================================
    # Phase 1: Train classification head with frozen backbone
    # =========================================================================
    print("\n--- Starting Phase 1: Train classification head (Frozen Backbone) ---")
    model.compile(
        optimizer=optimizers.Adam(learning_rate=1e-3),
        loss="binary_crossentropy",
        metrics=metrics
    )

    early_stop = callbacks.EarlyStopping(
        monitor="val_loss",
        patience=4,
        restore_best_weights=True
    )

    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=10,
        callbacks=[early_stop]
    )

    # =========================================================================
    # Phase 2: Fine-tune the last 30 layers of MobileNetV2
    # =========================================================================
    print("\n--- Starting Phase 2: Fine-tune last 30 layers (Backbone Unfrozen) ---")
    base_model.trainable = True
    for layer in base_model.layers[:-30]:
        layer.trainable = False

    model.compile(
        optimizer=optimizers.Adam(learning_rate=1e-5),
        loss="binary_crossentropy",
        metrics=metrics
    )

    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=10,
        callbacks=[early_stop]
    )

    # =========================================================================
    # Evaluation on Test Dataset
    # =========================================================================
    print("\n--- Evaluating on Holdout Test Set ---")
    y_true = []
    y_pred_probs = []

    for images, labels in test_ds:
        preds = model.predict(images, verbose=0)
        y_true.extend(labels.numpy().flatten())
        y_pred_probs.extend(preds.flatten())

    y_true = np.array(y_true)
    y_pred = (np.array(y_pred_probs) >= 0.5).astype(int)

    target_names = ["mixed (0)", "segregated (1)"]
    print("\nClassification Report:")
    print(classification_report(y_true, y_pred, target_names=target_names))

    print("Confusion Matrix:")
    cm = confusion_matrix(y_true, y_pred)
    print(cm)
    print(f"TN: {cm[0][0]}, FP: {cm[0][1]}, FN: {cm[1][0]}, TP: {cm[1][1]}")

    # =========================================================================
    # Save Model
    # =========================================================================
    os.makedirs(os.path.dirname(MODEL_SAVE_PATH), exist_ok=True)
    model.save(MODEL_SAVE_PATH)
    print(f"\nModel successfully saved to {MODEL_SAVE_PATH}")


if __name__ == "__main__":
    main()
