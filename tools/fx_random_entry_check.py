"""Phase 1 sanity: random entries on every pair, H1, in-sample 2017-2022, several seeds.
Expect avg R ~ 0 with zero costs and clearly negative with costs."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import bt_harness as H  # noqa: E402
from fx import config as C  # noqa: E402
from fx import costs as K  # noqa: E402
from fx.sanity import RandomEntry  # noqa: E402

rows = []
for pair in C.TRADE_PAIRS:
    for label, costs in (("zero", K.ZERO), ("default", K.DEFAULT)):
        Rs, n, swap = [], 0, 0.0
        for seed in (1, 2, 3):
            r = H.run(RandomEntry, pair, "H1", C.IS_START, C.IS_END, params=dict(seed=seed), costs=costs)
            t = r["trades"]
            Rs.extend(t["R"].dropna().tolist())
            n += len(t)
            swap += r["swap"]
        Rs = np.array(Rs)
        se = Rs.std(ddof=1) / np.sqrt(len(Rs))
        rows.append(dict(pair=pair, costs=label, trades=n, avg_R=Rs.mean(), se=se,
                         z=Rs.mean() / se, win_pct=100 * (Rs > 0).mean(), swap_usd=swap))
        print(rows[-1], flush=True)
df = pd.DataFrame(rows)
os.makedirs(C.REPORTS, exist_ok=True)
df.to_csv(os.path.join(C.REPORTS, "random_entry_check.csv"), index=False)
print(df.round(3).to_string(index=False))
