# QuickCart ER diagram (M1)

Single-tenant MVP — one dark store (`QuickCart Koramangala`).

```mermaid
erDiagram
    users ||--o| customer_profiles : has
    users ||--o| delivery_partners : has
    users ||--o{ addresses : has
    users ||--o| carts : has
    users ||--o{ orders : places
    users ||--o{ notifications : receives

    categories ||--o{ products : contains
    brands ||--o{ products : optional
    products ||--o{ product_images : has
    products ||--o{ cart_items : in
    products ||--o{ order_items : snapshot
    products ||--o{ inventories : stocked

    stores ||--o{ inventories : holds
    stores ||--o{ orders : fulfills
    stores ||--o{ carts : scoped

    carts ||--o{ cart_items : contains

    coupons ||--o{ orders : applied

    orders ||--o{ order_items : lines
    orders ||--o| payments : has
    orders ||--o| delivery_assignments : assigned
    orders }o--|| addresses : ships_to

    delivery_partners ||--o{ delivery_assignments : accepts
    delivery_assignments ||--o{ delivery_tracking_events : emits

    stores ||--o{ inventory_movements : logs
    products ||--o{ inventory_movements : affects

    users {
        uuid id PK
        string email UK
        string password_hash
        string display_name
        string phone
        string role
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }

    customer_profiles {
        uuid id PK
        uuid user_id FK UK
        string preferred_language
    }

    delivery_partners {
        uuid id PK
        uuid user_id FK UK
        string vehicle_type
        bool is_available
        decimal rating
        int total_deliveries
    }

    products {
        uuid id PK
        uuid category_id FK
        uuid brand_id FK
        string name
        string slug UK
        decimal mrp
        decimal price
        bool is_trending
    }

    stores {
        uuid id PK
        string code UK
        string name
        int delivery_eta_minutes
    }

    inventories {
        uuid id PK
        uuid store_id FK
        uuid product_id FK
        int quantity_on_hand
        int reorder_level
    }

    orders {
        uuid id PK
        uuid user_id FK
        uuid store_id FK
        uuid address_id FK
        string status
        decimal total
        timestamptz placed_at
    }

    delivery_assignments {
        uuid id PK
        uuid order_id FK UK
        uuid partner_id FK
        string status
    }

    audit_logs {
        uuid id PK
        uuid actor_user_id FK
        string action
        jsonb details
    }

    idempotency_records {
        uuid id PK
        string key UK
        int response_status
        jsonb response_body
    }
```