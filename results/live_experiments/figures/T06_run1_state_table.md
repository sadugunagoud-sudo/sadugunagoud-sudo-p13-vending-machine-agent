| Present State | Coin = 10 (Next / Rel, Chg) | Coin = 20 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S1 / 0, 0 | S0 / 1, 5 |
| S1 | S0 / 1, 5 | S0 / 1, 15 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S1: 10 / rel=0, chg=0
    S0 --> S0: 20 / rel=1, chg=5
    S1 --> S0: 10 / rel=1, chg=5 | 20 / rel=1, chg=15
```
