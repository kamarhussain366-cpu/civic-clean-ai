"""
================================================================================
Civic Clean AI - Garbage Verification & Severity Classification Model Trainer
================================================================================

This script trains a Transfer Learning deep learning model based on MobileNetV2
to classify civic cleanliness images into 4 target classes:
  0: not_garbage   - Clean street / non-litter scene
  1: small_litter  - Individual wrappers, bottles, single-item trash
  2: medium        - Small pile of garbage, overflowing small bin
  3: large_dump    - Massive illegal garbage dump, construction debris, biohazard

Output artifacts produced:
  - backend/ml_training/model/verification_model.h5
  - backend/ml_training/model/classes.txt

Usage:
  python train_verification_model.py --data_dir ./data --epochs 15
  python train_verification_model.py --create_sample_data   # Generates sample images for quick dry-run test
"""

import os
import sys
import argparse
from pathlib import Path

# ------------------------------------------------------------------------------
# 1. Configuration & Constants
# ------------------------------------------------------------------------------
# Image dimensions expected by MobileNetV2
IMG_WIDTH = 224
IMG_HEIGHT = 224
IMG_CHANNELS = 3
BATCH_SIZE = 16
DEFAULT_EPOCHS = 15

# Expected class names and their target order
CLASS_NAMES = ["not_garbage", "small_litter", "medium", "large_dump"]

# Default output locations
BASE_DIR = Path(__file__).resolve().parent
MODEL_OUTPUT_DIR = BASE_DIR / "model"
MODEL_FILE_PATH = MODEL_OUTPUT_DIR / "verification_model.h5"
CLASSES_FILE_PATH = MODEL_OUTPUT_DIR / "classes.txt"
DEFAULT_DATA_DIR = BASE_DIR / "data"


def build_model(num_classes: int = 4):
    """
    Builds the Transfer Learning model using MobileNetV2.
    
    Why MobileNetV2?
    - Lightweight architecture optimized for mobile and web servers.
    - Pre-trained on 1.4 million ImageNet images, already recognizing generic shapes, textures, edges.
    - Fast inference time (20-50ms per image on CPU), perfect for real-time API responses.
    """
    import tensorflow as tf
    from tensorflow.keras import layers, models
    from tensorflow.keras.applications import MobileNetV2

    print("\n[Step 2/5] Initializing MobileNetV2 backbone (ImageNet weights)...")
    
    # Load pretrained MobileNetV2 without the top classification head
    base_model = MobileNetV2(
        weights="imagenet",
        include_top=False,
        input_shape=(IMG_WIDTH, IMG_HEIGHT, IMG_CHANNELS)
    )

    # Freeze base layers: preserve learned feature extractors
    base_model.trainable = False

    # Construct the custom classification head
    inputs = tf.keras.Input(shape=(IMG_WIDTH, IMG_HEIGHT, IMG_CHANNELS))
    x = base_model(inputs, training=False)
    
    # Global Average Pooling flattens (7, 7, 1280) feature maps to 1280 feature vector
    x = layers.GlobalAveragePooling2D(name="global_avg_pool")(x)
    
    # Dense layer with ReLU activation and Dropout to prevent overfitting
    x = layers.Dense(128, activation="relu", name="dense_features")(x)
    x = layers.Dropout(0.2, name="dropout_regularization")(x)
    
    # Final Dense output layer with softmax activation for 4 mutually exclusive classes
    outputs = layers.Dense(num_classes, activation="softmax", name="predictions")(x)

    model = models.Model(inputs=inputs, outputs=outputs, name="CivicClean_MobileNetV2")

    # Compile model with categorical cross-entropy and Adam optimizer
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.0001),
        loss="categorical_crossentropy",
        metrics=["accuracy"]
    )

    print("\nModel Architecture Summary:")
    model.summary()
    return model


def get_data_augmentor():
    """
    Returns an ImageDataGenerator with real-world augmentations.
    
    Data augmentation artificially expands the training set by applying
    random transformations that civic photos encounter in the field:
    - Slight rotations (phone held at angle)
    - Horizontal flips (left/right viewpoint)
    - Zoom (varied distance to waste pile)
    - Brightness shifts (sunlight vs overcast shadow)
    """
    from tensorflow.keras.preprocessing.image import ImageDataGenerator

    train_datagen = ImageDataGenerator(
        rescale=1.0 / 255.0,            # Normalize pixel values from [0, 255] to [0.0, 1.0]
        rotation_range=20,              # Randomly rotate images by up to 20 degrees
        width_shift_range=0.1,          # Horizontal translation
        height_shift_range=0.1,         # Vertical translation
        zoom_range=0.15,                # Random zoom in/out
        horizontal_flip=True,           # Random horizontal flip
        brightness_range=[0.8, 1.2],    # Random lighting variance
        validation_split=0.2            # 80% train, 20% validation split
    )

    return train_datagen


def load_dataset(data_dir: Path):
    """
    Loads images from the dataset directory structured as:
      <data_dir>/
        ├── not_garbage/
        ├── small_litter/
        ├── medium/
        └── large_dump/
        
    Returns (train_generator, val_generator) or (None, None) if empty.
    """
    if not data_dir.exists():
        print(f"\n[Warning] Dataset directory '{data_dir}' does not exist.")
        return None, None

    # Check for subdirectories
    subdirs = [d.name for d in data_dir.iterdir() if d.is_dir()]
    print(f"Found class folders in '{data_dir}': {subdirs}")

    # Count total images
    valid_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    total_images = sum(
        1 for p in data_dir.glob("**/*") if p.suffix.lower() in valid_exts
    )

    if total_images == 0:
        print(f"[Notice] No images found inside '{data_dir}'.")
        return None, None

    print(f"Found {total_images} total images across classes.")

    datagen = get_data_augmentor()

    train_generator = datagen.flow_from_directory(
        directory=str(data_dir),
        target_size=(IMG_WIDTH, IMG_HEIGHT),
        batch_size=BATCH_SIZE,
        classes=CLASS_NAMES,
        class_mode="categorical",
        subset="training",
        shuffle=True
    )

    val_generator = datagen.flow_from_directory(
        directory=str(data_dir),
        target_size=(IMG_WIDTH, IMG_HEIGHT),
        batch_size=BATCH_SIZE,
        classes=CLASS_NAMES,
        class_mode="categorical",
        subset="validation",
        shuffle=False
    )

    return train_generator, val_generator


def create_sample_dataset(data_dir: Path, samples_per_class: int = 5):
    """
    Generates synthetic sample images for dry-running the training script
    before large datasets (TACO/TrashNet) are downloaded by the user.
    """
    from PIL import Image, ImageDraw

    print(f"\nCreating synthetic dataset at '{data_dir}' with {samples_per_class} images per class...")
    data_dir.mkdir(parents=True, exist_ok=True)

    colors = {
        "not_garbage": (34, 197, 94),     # Green
        "small_litter": (234, 179, 8),    # Yellow
        "medium": (249, 115, 22),         # Orange
        "large_dump": (239, 68, 68),      # Red
    }

    for class_name, color in colors.items():
        class_folder = data_dir / class_name
        class_folder.mkdir(parents=True, exist_ok=True)

        for i in range(samples_per_class):
            img_path = class_folder / f"sample_{i + 1}.jpg"
            img = Image.new("RGB", (IMG_WIDTH, IMG_HEIGHT), color=(240, 240, 240))
            draw = ImageDraw.Draw(img)

            # Draw shapes resembling waste or clean street
            draw.rectangle([20, 20, 204, 204], fill=color)
            draw.rectangle([40, 40, 184, 184], fill=(255, 255, 255))
            draw.text((30, 100), f"{class_name}\nSample {i+1}", fill=(0, 0, 0))

            img.save(img_path, "JPEG")

    print("Sample dataset successfully created.")


def save_artifacts(model, class_order):
    """
    Saves:
    1. Keras/TensorFlow model file (verification_model.h5)
    2. classes.txt file mapping index to label name
    """
    MODEL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Save Model
    print(f"\n[Step 5/5] Saving trained model to '{MODEL_FILE_PATH}'...")
    model.save(str(MODEL_FILE_PATH))
    print(f"[OK] Model saved successfully: {MODEL_FILE_PATH}")

    # 2. Save Classes Order text file
    print(f"Saving class order to '{CLASSES_FILE_PATH}'...")
    with open(CLASSES_FILE_PATH, "w", encoding="utf-8") as f:
        for idx, label in enumerate(class_order):
            f.write(f"{idx}:{label}\n")
    print(f"[OK] Class order saved: {CLASSES_FILE_PATH}")


def main():
    parser = argparse.ArgumentParser(description="Civic Clean AI Verification Model Training Script")
    parser.add_argument("--data_dir", type=str, default=str(DEFAULT_DATA_DIR),
                        help="Path to labeled training dataset with class subfolders")
    parser.add_argument("--epochs", type=int, default=DEFAULT_EPOCHS,
                        help="Number of training epochs (default: 15)")
    parser.add_argument("--create_sample_data", action="store_true",
                        help="Generate a synthetic dataset to test the training pipeline immediately")
    args = parser.parse_args()

    data_dir = Path(args.data_dir).resolve()
    print("=================================================================")
    print("  Civic Clean AI - Verification & Severity Model Training")
    print("=================================================================")
    print(f"Dataset path:    {data_dir}")
    print(f"Output model:    {MODEL_FILE_PATH}")
    print(f"Target classes:  {CLASS_NAMES}")
    print(f"Training epochs: {args.epochs}")

    # Optionally create synthetic sample dataset for testing
    if args.create_sample_data or not data_dir.exists():
        create_sample_dataset(data_dir, samples_per_class=6)

    # Load dataset
    print("\n[Step 1/5] Loading and augmenting dataset...")
    train_gen, val_gen = load_dataset(data_dir)

    if train_gen is None or train_gen.samples == 0:
        print("\n[Error] No training data found.")
        print(f"Please populate '{data_dir}' with subfolders:")
        for c in CLASS_NAMES:
            print(f"  - {data_dir / c}/")
        print("Or run with --create_sample_data to generate test images.")
        sys.exit(1)

    # Build model
    model = build_model(num_classes=len(CLASS_NAMES))

    # Train model
    print(f"\n[Step 4/5] Training for {args.epochs} epochs...")
    history = model.fit(
        train_gen,
        epochs=args.epochs,
        validation_data=val_gen,
        verbose=1
    )

    # Save artifacts
    save_artifacts(model, CLASS_NAMES)

    print("\n=================================================================")
    print("[SUCCESS] Training pipeline complete!")
    print(f"Trained model: {MODEL_FILE_PATH}")
    print(f"Class labels:  {CLASSES_FILE_PATH}")
    print("You can now run inference via verification_service.py in the main API.")
    print("=================================================================\n")


if __name__ == "__main__":
    main()
