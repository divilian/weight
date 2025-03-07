import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from statsmodels.nonparametric.smoothers_lowess import lowess

c = pd.read_csv("calorie_tracking.csv", parse_dates=['Date'])

c_nona = c.dropna(subset=['Weight'])
c_nona['Date_numeric'] = mdates.date2num(c_nona.Date)
smoothed = lowess(c_nona.Weight, c_nona.Date_numeric, frac=.15)

fig, ax = plt.subplots(nrows=2, ncols=1, figsize=(12,6))
ax[0].plot(c.Date, c.Calories, color="orange")
ax[0].set_title("Calories consumed")
ax[0].set_ylabel("Cals")
ax[0].set_ylim(1750, None)
ax[0].axhline(y=1800, linestyle="dotted", color="black")
ax[0].axhline(y=2000, linestyle="dotted", color="gray")
ax[1].plot(c.Date, c.Weight, color="blue")
ax[1].set_title("Weight")
ax[1].set_ylabel("Pounds")
ax[1].set_ylim((190,240))
ax[1].plot(mdates.num2date(smoothed[:,0]), smoothed[:,1], color="red")
for y in range(190,240,10):
    ax[1].axhline(y=y, linestyle="dotted", color="gray")
for y in range(195,245,10):
    ax[1].axhline(y=y, linestyle="dotted", linewidth=.5, color="gray")

plt.show()

m, b = np.polyfit(c_nona.Date_numeric, c_nona.Weight, 1)
if m > 0:
    print(f"You're gaining weight at a rate of {m*7:.2f} lbs/week.")
else:
    print(f"You're losing weight at a rate of {-m*7:.2f} lbs/week.")
