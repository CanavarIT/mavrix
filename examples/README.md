# Examples

```bash
mavrix run examples/fizzbuzz.mvx
mavrix build examples/classes.mvx --print      # see the Python it becomes
```

`modules/` shows how one `.mvx` file uses another:

```bash
cd examples/modules && mavrix run main.mvx
```
