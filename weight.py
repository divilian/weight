import polars as pl
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import datetime as dt
from dateutil.relativedelta import relativedelta
from statsmodels.nonparametric.smoothers_lowess import lowess

def float_month_range(start:dt.date, end:dt.date):
    current = start.replace(day=1)
    end = end.replace(day=1)
    while current <= end:
        yield mdates.date2num(current)
        current += relativedelta(months=1)


pl.Config.set_tbl_rows(1000)
c = pl.read_csv("calorie_weight.csv", schema_overrides={"date": pl.Date})

c_nonulls = (
    c.drop_nulls(subset=['weight']).
    with_columns(pl.col("date").map_elements(mdates.date2num,
        return_dtype=float).
        alias("date_nm"))
)

smoothed = lowess(c_nonulls["weight"], c_nonulls["date_nm"], frac=.15)
smoothed_cals = lowess(c_nonulls["calories"], c_nonulls["date_nm"], frac=.25)

fig, ax = plt.subplots(nrows=2, ncols=1, figsize=(12,6))
ax[0].plot(c["date"], c["calories"], color="orange")
ax[0].set_title("Calories consumed")
ax[0].set_ylabel("Cals")
ax[0].set_ylim(1750, None)
ax[0].axhline(y=1800, linestyle="dotted", color="black")
ax[0].axhline(y=2000, linestyle="dotted", color="gray")
ax[0].plot(mdates.num2date(smoothed_cals[:,0]), smoothed_cals[:,1],
    color="green")
ax[0].plot(c["date"], c["weight"], color="blue")
ax[1].set_title("Weight")
ax[1].set_ylabel("Pounds")
ax[1].set_ylim((190,240))
ax[1].plot(mdates.num2date(smoothed[:,0]), smoothed[:,1], color="red")
for y in range(190,240,10):
    ax[1].axhline(y=y, linestyle="dotted", color="gray")
for y in range(195,245,10):
    ax[1].axhline(y=y, linestyle="dotted", linewidth=.5, color="gray")
for x in float_month_range(c['date'][0], c['date'][-1]):
    ax[0].axvline(x=x, linestyle="dashdot", linewidth=.5, color="gray")
    ax[1].axvline(x=x, linestyle="dashdot", linewidth=.5, color="gray")

fig.tight_layout()
fig.savefig("weight.png")

m, b = np.polyfit(c_nonulls["date_nm"], c_nonulls["weight"], 1)
if m > 0:
    print(f"You're gaining weight at a rate of {m*7:.2f} lbs/week.")
else:
    print(f"You're losing weight at a rate of {-m*7:.2f} lbs/week.")
