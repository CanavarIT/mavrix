# Mavrix Language Reference (v0.2)

Files end in **`.mvx`**. One statement per line. Blocks open with a keyword and close with `end`
(you may write `end if`, `end repeat`, … for clarity — a wrong name is an error). Indentation is optional.
Comments start with `#`. Lines may continue inside `()`, `[]`, `{}` or after a trailing `\`.

## Values
| Mavrix | Meaning |
|---|---|
| `42`, `3.14`, `1_000`, `0xFF`, `2j` | numbers |
| `"text"`, `'text'`, `"""many lines"""` | text (escapes like `\n` work) |
| `f"Hi {name}, {x + 1}"` | text with values inside `{}` |
| `true`, `false`, `nothing` | `True`, `False`, `None` |
| `[1, 2]`, `(1, 2)`, `{"a": 1}`, `{1, 2}` | list, tuple, dictionary, set |

## Operators (lowest to highest priority)
| Operator | Notes |
|---|---|
| `x if cond else y` | choose a value (`otherwise` works instead of `else`) |
| `or` · `and` · `not` | logic |
| `==  !=  <  >  <=  >=  in  not in` | comparisons (can be chained: `1 < x < 5`) |
| `is` · `is not` | `==` · `!=` (with `nothing`: Python’s `is` · `is not`) |
| `is equal to` · `is not equal to` | `==` · `!=` |
| `is greater than` · `is less than` | `>` · `<` |
| `is at least` · `is at most` | `>=` · `<=` |
| `list contains x` · `list does not contain x` | `x in list` · `x not in list` |
| `\|  ^  &  <<  >>` | bit operators |
| `+  -` | add, subtract (and join text / lists) |
| `*  /  //  %  mod` | multiply, divide, whole-number divide, remainder (`mod` = `%`) |
| `-x  +x  ~x  length of x` | unary (`length of x` = `len(x)`) |
| `**` | power |
| `f(x)  x[i]  x[a:b:c]  x.name` | call, index, slice, attribute |

## Statements

### Output and input
| Mavrix | Python |
|---|---|
| `say a, b` | `print(a, b)` |
| `say` | `print()` |
| `ask name "Prompt "` | `name = input("Prompt ")` |
| `ask number n "Prompt "` | `n = int(input("Prompt "))` |
| `ask decimal x "Prompt "` | `x = float(input("Prompt "))` |

### Variables
| Mavrix | Python |
|---|---|
| `set x = 5` · `set x to 5` · `x = 5` | `x = 5` |
| `set a, b = b, a` | `a, b = b, a` |
| `set items[0] = 9` · `set p.name = "Ada"` | item / attribute assignment |
| `change x by 2` · `increase x by 2` | `x += 2` |
| `decrease x by 2` | `x -= 2` |
| `multiply x by 2` · `divide x by 2` | `x *= 2` · `x /= 2` |
| `delete x` | `del x` |
| `global x` · `nonlocal x` | same |

### Decisions
```text
if condition then            # 'then' is optional
    ...
otherwise if other then      # 'else if' works too
    ...
otherwise                    # 'else' works too
    ...
end
```

### Loops
| Mavrix | Python |
|---|---|
| `repeat 5 times` … `end` | `for _ in range(5):` |
| `repeat forever` … `end` | `while True:` |
| `while cond` … `end` | `while cond:` |
| `for each x in items` … `end` | `for x in items:` |
| `for each key, value in d.items()` | `for key, value in d.items():` |
| `count i from 1 to 10` … `end` | `for i in range(1, 11):` *(last number included)* |
| `count i from 10 to 0 step -2` … `end` | `for i in range(10, -1, -2):` |
| `stop loop` | `break` |
| `skip` | `continue` |
| `do nothing` | `pass` |

### Functions and classes
```text
define add(a, b = 1, *more, **options)
    give back a + b          # give back  →  return
end

class Dog(Animal)            # (Animal) is optional
    define __init__(self, name)
        set self.name = name
    end
end
```

### Errors
```text
try
    ...
on error ValueError as e     # type and 'as e' are both optional; repeat for more types
    ...
on error
    ...
always                       # optional, always runs
    ...
end
```
`fail "message"` raises `Exception("message")` · `fail ValueError("message")` raises that error ·
a bare `fail` inside `on error` re-raises · `ensure x > 0, "must be positive"` is an `assert`.

### Files and modules
```text
use math                     # import math
use math as m
use sqrt, pi from math       # from math import sqrt, pi
use * from math
use helpers                  # imports helpers.mvx (or helpers.py) next to your program

with open("notes.txt") as f
    say f.read()
end
```

### Comprehensions
```text
[x * x for each x in numbers if x > 0]
{n: n * n for each n in numbers}
{x for each x in numbers}
sum(x for each x in numbers)
```

## Anything Python-y?
Calls such as `items.append(3)` or `round(x, 2)` are ordinary expressions and work as-is.
Mavrix rejects Python-only spellings with a helpful message (`return` → `give back`, `def` → `define`,
`True` → `true`, …) so one program has one consistent style.

## Not supported yet
`lambda`, decorators, `yield`/generators, `async`, `match`, type hints, walrus `:=`, statements separated by `;`.
