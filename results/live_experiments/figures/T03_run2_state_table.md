| Present State | Coin = 5 (Next / Rel) | Coin = 10 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S1 / 0 | S2 / 0 |
| S1 | S2 / 0 | S3 / 0 |
| S2 | S3 / 0 | S0 / 1 |
| S3 | S0 / 1 | S0 / 1 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S1: 5 / rel=0
    S0 --> S2: 10 / rel=0
    S1 --> S2: 5 / rel=0
    S1 --> S3: 10 / rel=0
    S2 --> S3: 5 / rel=0
    S2 --> S0: 10 / rel=1
    S3 --> S0: 5 / rel=1 | 10 / rel=1
```
