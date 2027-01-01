# Laptop calorie capture demo

Run these commands from the project root in your KDE desktop session. The prototype uses Bash, KDialog, `flock`, and `notify-send`. The shortcut installer uses Plasma 5's shortcut service through `busctl`.

```bash
./laptop/capture-food
./laptop/install-shortcut
```

Press **Super+Space** from another app. The box shows today's demo total and opens ready for typing. Press **Enter** to submit or **Esc** to close it. The confirmation adds 100 demo calories per nonblank submission. The total resets at local midnight or when the desktop session's runtime directory is cleared. Food text appears in the transient notification.

The installer adds one shortcut launcher under `$XDG_DATA_HOME/kglobalaccel`, which defaults to `~/.local/share/kglobalaccel`. The launcher points to this checkout. Run the installer again after moving the checkout. To remove the shortcut and its launcher, run:

```bash
./laptop/install-shortcut --remove
```
