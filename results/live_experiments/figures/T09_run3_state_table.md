| Present State | Coin = 0 (Next / Rel) | Coin = 5 (Next / Rel) | Coin = 10 (Next / Rel) |
| --- | --- | --- | --- |
| **S0 (reset)** | S0 / 0 | S5 / 0 | S10 / 0 |
| S5 | S5 / 0 | S10 / 0 | S0 / 1 |
| S10 | S10 / 0 | S0 / 1 | S0 / 1 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S0: 0 / rel=0
    S0 --> S5: 5 / rel=0
    S0 --> S10: 10 / rel=0
    S5 --> S5: 0 / rel=0
    S5 --> S10: 5 / rel=0
    S5 --> S0: 10 / rel=1
    S10 --> S10: 0 / rel=0
    S10 --> S0: 5 / rel=1 | 10 / rel=1
```
