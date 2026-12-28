# RecallCheck

Checks food pantry items against FDA recalls.

```mermaid
flowchart LR
    FDA[FDA recall data] -->|weekly robot| FILE[recalls.json]
    FILE --> APP[Python app on Render]
    V[Volunteer] -->|item or barcode| APP
    APP -->|possible matches| V
    APP -->|who decided what| DB[(Neon Postgres)]
    M[Manager] -->|report, login needed| APP
```
