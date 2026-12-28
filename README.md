# lumen-common

Python modules the Lumen programs share: theme, settings store, system, config, distro, text I/O. Also
`lumen-keep`, which starts a session daemon again if it crashes (`lumen-keep lumen-power &` in autostart),
and `lumen-autostart`, which runs the user's lists of what starts: `autostart.x11`, `autostart.wayland` and, for both
sessions, `autostart`. What X11 and Wayland do each in its way is in `lumen_session_x11` and `lumen_session_wayland`.
`lumen_transition` animates the change from one wallpaper to another in both.

Part of [Lumen](https://github.com/lumen-session/lumen-session). Split out of `madkoding/lumen-wm`, with its history.

## Build

```sh
meson setup build --prefix=$PREFIX && meson install -C build
```

## Test

At run time and in its tests it uses: nothing else of Lumen. From a checkout of
[lumen-session](https://github.com/lumen-session/lumen-session), with this repository in `components/lumen-common`:

```sh
./fetch.sh && ./build.sh $PREFIX lumen-common && ./test.sh $PREFIX lumen-common
```
