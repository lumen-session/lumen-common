# lumen-common

Python modules the Lumen programs share: theme, settings store, system, config, distro, text I/O. Also
`lumen-keep`, which starts a session daemon again if it crashes (`lumen-keep lumen-power &` in autostart).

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
