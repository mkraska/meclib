## `[txt, isOK]: fb_floats_matrix(S, T, tol, [labels])`

- `txt` feedback text, only for the elements with a message (empty if all are right)
- `isOK` true if [[fb_floats()]] accepts every element
- `S` student's answer (content of a matrix input)
- `T` teacher's answer, a matrix of the same size (exact or with decimal numbers)
- `tol` relative tolerance of each number, as for [[fb_floats()]]: `0` with an exact answer test (`AlgEquiv(S, T)`)
- `labels` (optional) names of the elements in the feedback, as for [[fb_unit_matrix()]]

[Source](https://github.com/mkraska/meclib/blob/main/Maxima/fb_value.mac)

`fb_floats_matrix()` checks every element of a matrix (or vector) answer with [[fb_floats()]] and collects the messages, each element on a line of its own, starting with its label (x-component, y-component, z-component; Element i; Row i, column j; or a list of labels, see [[fb_unit_matrix()]]). Elements without a message are not mentioned. With `fb_dims` declared, the unit check of [[fb_floats()]] takes part.

A list instead of a matrix is taken as a column vector. If `S` is not a matrix or has a different size, `txt` says so and `isOK` is false. The PRT may have simplification off.

## Example

Coordinates of a point read from a sketch, `rC: transpose(matrix([0, b_1+b_2, 0]));`, `fb_dims: [a = "m", b_1 = "m", b_2 = "m", c_1 = "m", c_2 = "m"];`

PRT `rC`:

| Field                     | Value                                         |
|---------------------------|-----------------------------------------------|
| Feedback variables        | `[txt, isOK]: fb_floats_matrix(S_rC, rC, 0);` |
| Answer test               | AlgEquiv                                      |
| SAns                      | `S_rC`                                        |
| TAns                      | `rC`                                          |
| Quiet                     | Yes                                           |
| Feedback (true and false) | `{@txt@}`                                     |

| model answer | student's answer | feedback |
|---|---|---|
| `[0, b_1+b_2, 0]` | `[0, b_1, b_1]` | y-component: Your result is right except for a missing term. z-component: Unexpected variable b₁. |
| `[-a, 0, c_2]` | `[a, 0, c_1]` | x-component: Check the sign. z-component: Unexpected variable c₁. Missing variable c₂. |
| `[a, 0, c_1]` | `[a, 0, 2*c_1]` | z-component: Evaluated, your answer is <u>2</u>·c₁. The value is too large by at least 100%. |
| `[a, 0, c_1]` | `[0, 0, c_1]` | x-component: Missing variable a. |

See also [[Matrix Feedback]], [[fb_unit_matrix()]] for numbers, [[fb_vars_matrix()]].
