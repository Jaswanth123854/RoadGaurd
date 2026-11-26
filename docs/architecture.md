# RoadGuard AI — System Architecture (v2.0)

## 1. End-to-End Intelligent Highway Inspection Pipeline

```mermaid
flowchart TD
    A["User / Mobile Field Inspector (Image, Camera, Video, Optional GPS)"] --> B["React + Vite Frontend (Leaflet Map, Recharts, Mobile UI)"]
    B -->|"Multipart Upload / REST JSON"| C["FastAPI REST API (/api/*)"]
    C --> D["Validation & Streaming Frame Extraction (Pillow / OpenCV)"]
    D --> E{"Trained RDD Weights Present?"}
    E -->|"Yes"| F["YOLOv8 Deep Learning Model (TRAINED_MODEL)"]
    E -->|"No & Fallback Enabled"| G["OpenCV Surface Anomaly Preview (DEMO_MODE)"]
    F --> H["Damage Detections (D00, D10, D20, D40 + BBox + Confidence)"]
    G --> H
    H --> I["Explainable AI Saliency & Classification Rationale"]
    H --> J["Severity Assessment Engine (0-100 Score)"]
    J --> K["Estimated Road Condition Index (100=Optimal, 0=Critical)"]
    K --> L["Traffic-Aware Repair Priority Ranking Engine"]
    H --> M["Maintenance Recommendation & Task Workflow"]
    I --> N["SQLite Database (Safe Migrated SQLAlchemy Schema)"]
    L --> N
    M --> N
    N --> O["Dashboard / GPS Map / Road Segments / AI Assistant / PDF Reports"]
```

## 2. Extended SQLite Database Schema

```mermaid
erDiagram
    ROAD_SEGMENTS ||--o{ INSPECTIONS : groups
    ROAD_SEGMENTS ||--o{ VIDEO_INSPECTIONS : groups
    ROAD_SEGMENTS ||--o{ MAINTENANCE_TASKS : tracks
    INSPECTIONS ||--o{ DETECTIONS : contains
    INSPECTIONS ||--o{ MAINTENANCE_TASKS : triggers
    VIDEO_INSPECTIONS ||--o{ VIDEO_FRAME_DETECTIONS : samples
    ROAD_SEGMENTS {
        string id PK
        string segment_code UK
        string name
        string road_category
        string road_importance
        int traffic_volume_aadt
        string traffic_level
        float traffic_weight
    }
    INSPECTIONS {
        string id PK
        string filename
        float latitude
        float longitude
        string road_segment_id FK
        float overall_severity_score
        string overall_severity
        float condition_score
        string condition_category
        float priority_score
        string priority_level
        string explanation_image_path
        string explanation_method
        string maintenance_status
    }
    DETECTIONS {
        int id PK
        string inspection_id FK
        string damage_class
        float confidence
        float severity_score
        string severity_category
        text recommendation
    }
    VIDEO_INSPECTIONS {
        string id PK
        string filename
        float duration_seconds
        int analyzed_frames_count
        int total_detections
        float condition_score
        float priority_score
    }
    MAINTENANCE_TASKS {
        string id PK
        string inspection_id FK
        string road_segment_id FK
        string assigned_to
        string priority
        string status
        string before_image_path
        string after_image_path
    }
```

## 3. Scoring & Explainability Notes

- **Estimated AI Road Condition Index (`0–100`)**: Higher values represent better estimated road condition (`100` = undamaged, `0` = severe multi-defect distress). Clearly labeled as a preliminary AI surface estimate rather than an official engineering PCI.
- **Traffic-Aware Repair Priority (`0–100`)**: Combines severity, defect count, area density, worst damage class urgency, inspection age, and manually entered AADT/road importance. Traffic values are never fabricated.
- **Explainable AI Overlay**: Distinguishes model-region saliency overlays from OpenCV heuristic previews and never mislabels overlays as Grad-CAM.
