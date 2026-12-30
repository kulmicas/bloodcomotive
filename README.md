# Bloodcomotive

`sl`, the steam locomotive you meet when you mistype `ls`, rewritten in Blood. The command is `bsl`.

```sh
blood build --opt 3 --lto full -o build/bsl
build/bsl
```

`-l` little train, `-c` C51, `-F` it flies, `-a` accident, `-w` warp: no pause between frames.

## Speed

Apple silicon, median, against `sl` 5.03 with its sleep removed:

| | sl | bsl -w | |
|---|---|---|---|
| Drawing a frame, 80x24 | 31.7 µs | 0.20 µs | 160x |
| Drawing a frame, 200x50 | 60.2 µs | 0.22 µs | 268x |
| Whole run, CPU, 80x24 | 8.0 ms | 1.8 ms | 4.5x |
| Whole run, CPU, 200x50 | 20.9 ms | 1.9 ms | 11x |

An empty C program takes 1.4 ms of that whole run. The drawing rows for `sl` include its one write
per frame; `bsl -w` writes once at the end.

## Tests

`blood test`, and `python3 tests/frames.py build/bsl path/to/sl.c`, which checks every frame against
the original.

The train is Toyoda Masashi's: see `LICENSE`.
