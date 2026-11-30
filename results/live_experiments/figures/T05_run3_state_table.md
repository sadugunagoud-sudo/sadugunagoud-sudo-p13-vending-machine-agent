| Present State | Coin = 10 (Next / Rel) | Coin = 20 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S1 / 0 | S0 / 1 |
| S1 | S0 / 1 | S0 / 1 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S1: 10 / rel=0
    S0 --> S0: 20 / rel=1
    S1 --> S0: 10 / rel=1 | 20 / rel=1
```
