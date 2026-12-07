"""In-sample / out-of-sample split and rolling walk-forward windows (2-year train, 6-month test)."""
import datetime as dt

from fx import config as C


def walk_forward(start=dt.datetime(2017, 1, 1), end=C.OOS_END, train_years=2, test_months=6):
    """Yield (train_start, train_end, test_start, test_end), rolling by `test_months`.
    Windows are evaluated only on their unseen test half-year."""
    def add_months(d, m):
        y, mo = divmod(d.month - 1 + m, 12)
        return d.replace(year=d.year + y, month=mo + 1)
    out = []
    ts = start
    while True:
        te = add_months(ts, 12 * train_years)
        xe = add_months(te, test_months)
        if xe > end:
            break
        out.append((ts, te, te, xe))
        ts = add_months(ts, test_months)
    return out
