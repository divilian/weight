#!/usr/bin/env python3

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

fig, ax = plt.subplots(nrows=2, ncols=1, figsize=(14,8), sharex=True)
#fig, ax = plt.subplots(nrows=1, ncols=1, figsize=(14,5))
ax[0].plot(c["date"], c["calories"], color="orange")
ax[0].set_title("Calories consumed")
ax[0].set_ylabel("Cals")
ax[0].set_ylim(1550, None)
ax[0].axhline(y=1700, linestyle="dotted", color="black")
ax[0].axhline(y=2000, linestyle="dotted", color="gray")
ax[0].annotate(
    "Original goal",
    xy=(dt.date(year=2025,month=1,day=10),2000),
    textcoords="offset points",
    xytext=(0,5),
    color='gray',
    ha='center'
)
ax[0].annotate(
    "Revised goal",
    xy=(dt.date(year=2025,month=5,day=1),1700),
    textcoords="offset points",
    xytext=(0,5),
    color='black',
    ha='center'
)
ax[0].plot(mdates.num2date(smoothed_cals[:,0]), smoothed_cals[:,1],
    linewidth=.5, color="green")
ax[0].plot(c["date"], c["weight"], color="blue")

ax[1].set_title("Weight")
ax[1].set_ylabel("Pounds")
ax[1].set_ylim((190,240))
ax[1].set_xlim(
    dt.datetime(year=2025,month=1,day=1),
    dt.datetime.combine(c["date"].max(), dt.time())
)
ax[1].plot(mdates.num2date(smoothed[:,0]), c_nonulls["weight"],
    linestyle="dashed", linewidth=.5, color="red")
ax[1].plot(mdates.num2date(smoothed[:,0]), smoothed[:,1], color="red")
for y in range(190,240,10):
    ax[1].axhline(y=y, linestyle="dotted", color="gray")
for y in range(195,245,10):
    ax[1].axhline(y=y, linestyle="dotted", linewidth=.5, color="gray")
for x in float_month_range(c['date'][0], c['date'][-1]):
    ax[0].axvline(x=x, linestyle="dashdot", linewidth=.5, color="gray")
    ax[1].axvline(x=x, linestyle="dashdot", linewidth=.5, color="gray")

# Event-specific annotations.
ax[1].annotate(
    "Edinburgh",
    xy=(dt.date(year=2025,month=7,day=17),212),
    textcoords="offset points",
    xytext=(-5,20),
    ha='center',
    arrowprops=dict(arrowstyle='->')
)
ax[1].annotate(
    "Denver",
    xy=(dt.date(year=2025,month=8,day=21),210),
    textcoords="offset points",
    xytext=(5,20),
    ha='center',
    arrowprops=dict(arrowstyle='->')
)
ax[1].annotate(
    "Chak/Mink/Greta",
    xy=(dt.date(year=2025,month=10,day=17),212),
    textcoords="offset points",
    xytext=(1,20),
    ha='center',
    arrowprops=dict(arrowstyle='->')
)

fig.tight_layout()
fig.savefig("weight.png")
fig.savefig("weight.pdf")

m, b = np.polyfit(c_nonulls["date_nm"], c_nonulls["weight"], 1)
if m > 0:
    print(f"You're gaining weight at a rate of {m*7:.2f} lbs/week.")
else:
    print(f"You're losing weight at a rate of {-m*7:.2f} lbs/week.")
