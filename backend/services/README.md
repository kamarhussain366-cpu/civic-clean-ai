# Civic Clean AI - Services Directory

This directory is designated for pluggable business logic and future AI/ML microservices.
The database schema already includes fields for these AI features (`severity`, `is_verified`, `cluster_id`, `after_photo_path`).

Planned AI Service Modules:
1. `ai_classifier.py`
   - Vision-based waste classification (plastic, organic, construction debris, toxic).
   - Automatic severity rating calculation (Low, Medium, High, Critical).

2. `ai_verifier.py`
   - Image validity check to prevent spoofing / non-garbage submissions.
   - Calculates confidence score and updates `is_verified`.

3. `hotspot_clustering.py`
   - Geospatial clustering algorithm (e.g., DBSCAN) over lat/long reports to identify waste hotspots.
   - Assigns `cluster_id` and triggers cleanup campaigns.

4. `before_after_matcher.py`
   - Compares initial `photo_path` and cleanup proof `after_photo_path` using image similarity and feature matching.
   - Automatically approves transition from `In Progress` to `Cleaned`.
