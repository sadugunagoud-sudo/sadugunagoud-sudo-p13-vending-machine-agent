| Present State | Coin = 0 (Next / Rel, Chg) | Coin = 5 (Next / Rel, Chg) | Coin = 10 (Next / Rel, Chg) |
| --- | --- | --- | --- |
| **S0 (reset)** | S0 / 0, 0 | S5 / 0, 0 | S10 / 0, 0 |
| S5 | S5 / 0, 0 | S10 / 0, 0 | S15 / 0, 0 |
| S10 | S10 / 0, 0 | S15 / 0, 0 | S0 / 1, 0 |
| S15 | S15 / 0, 0 | S0 / 1, 0 | S0 / 1, 5 |

```mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S0: 0 / rel=0, chg=0
    S0 --> S5: 5 / rel=0, chg=0
    S0 --> S10: 10 / rel=0, chg=0
    S5 --> S5: 0 / rel=0, chg=0
    S5 --> S10: 5 / rel=0, chg=0
    S5 --> S15: 10 / rel=0, chg=0
    S10 --> S10: 0 / rel=0, chg=0
    S10 --> S15: 5 / rel=0, chg=0
    S10 --> S0: 10 / rel=1, chg=0
    S15 --> S15: 0 / rel=0, chg=0
    S15 --> S0: 5 / rel=1, chg=0 | 10 / rel=1, chg=5
```
