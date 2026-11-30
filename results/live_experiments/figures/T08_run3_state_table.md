| Present State | Coin = 10 (Next / Rel, Chg) | Coin = 20 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S10 / 0, 0 | S0 / 1, 0 |
| S10 | S0 / 1, 0 | S0 / 1, 10 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S10: 10 / rel=0, chg=0
    S0 --> S0: 20 / rel=1, chg=0
    S10 --> S0: 10 / rel=1, chg=0 | 20 / rel=1, chg=10
```
