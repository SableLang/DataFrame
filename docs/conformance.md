# Results beside those of Polars and pandas

Results are those of Polars and pandas on the same input, but for what is below. `tools/conformance/check.py`
compares 249 cases with both on random frames, of every operation of expressions, frames, groups, joins,
windows, time and text, each at once and as a lazy query. It was made with
Polars 2.2.0 and pandas 3.1.2. Integers may be of another width: counts are I64.

This file is written by `check.py --differences`, from the notes beside the cases: change it there.

## Unlike both

| What | How it is |
|---|---|
| integers past their type | An integer, Decimal or time past what its type holds is an error that names the row. Both libraries wrap integers: the wrong number, without a word. |
| the mean of times | It is rounded down to the column's unit; Polars rounds a Datetime's to the nearest and a Duration's toward zero. |
| the order of `joinedAsOf` | Neither frame need be sorted, and the rows keep the left's order; both libraries want sorted keys. |
| patterns are texts | A text is searched for as it is, and only a `Regex` is one; Polars and pandas read any text as a regex unless told otherwise. |
| what a word is in `titlecased` | Words are Unicode's (UAX 29): `it's` and `a.b` are one each. Polars and Python start a word after anything that is no letter. |
| the edges of a histogram's bins | `histogram` is NumPy's, which the case is compared with: a bin has its start and not its end, but the last has both. `hist` of Polars and `cut` of pandas have the end and not the start. |

## Unlike Polars, as pandas where it has it

| What | How it is |
|---|---|
| the scale of a Decimal product | A Decimal product keeps every digit: its scale is the sum of both. Polars rounds to the larger of the two scales. |
| the scale of a Decimal quotient | A quotient of Decimals is rounded to the larger of their scales, and to 6 places at least; Polars has the larger of the two alone. |
| an element past a list's end | `element(at:)` is null where the list is too short; `list.get` of Polars is an error unless told otherwise. |
| the text of a small float | A float below 0.0001 is written with an exponent, `1e-05`, as by Sable and pandas; Polars writes `0.00001`. |
| the mean of Decimals | The mean of Decimals is a Decimal of 6 places at least; Polars makes it a float. |
| quantiles between two values | A quantile between two values is on the line from one to the other, as in pandas and NumPy; Polars takes the nearer unless told `interpolation="linear"`. |
| the correlation of one pair | It is null where there are fewer than two pairs, as the variance is; Polars has NaN. |
| the greatest and least values | `greatest` and `least` give no more than there are, in their order; Polars's `top_k` and `bottom_k` fill up with nulls and leave the order open. |
| the keys of a full join | A pair of key columns is one column, as in pandas; Polars has both for `.Full` unless told `coalesce=True`. |
| two keys as near in `joinedAsOf` | `.Nearest` takes the earlier of two keys that are as near, as in pandas; Polars takes the later. |
| a pivot's empty cells | Where a group has no row of a value the cell is null, a sum's and a count's too, as in a pivot table of pandas; Polars has 0 for those two. |
| the order of columns put under each other | `.Vertical` finds columns by their names, as pandas does; Polars refuses frames whose columns are in another order. |
| frames of unlike lengths beside each other | `.Horizontal` has nulls after the rows of a shorter frame, as pandas does; Polars refuses it by that name, and has `horizontal_extend` for it. |
| an empty list in `exploded` | It makes a row with a null, as in pandas, so that no row of the frame is lost; Polars leaves the row out unless told `empty_as_null=True`. |
| a null in a running sum | `cumulative` leaves a null out, so its row has the sum so far, as SQL has it and pandas with `expanding`; `cum_sum` of Polars has a null there. |
| `relativeChange` after a null | It is null after a null, as in pandas; `pct_change` of Polars goes back to the last value there is. |
| the first of windows that overlap | Every window that has a row is there; Polars starts with the one that the first row's own step starts, and leaves out those before it. |
| steps of 7 days | `.days(7)` is `.weeks(1)`, which starts on a Monday; `7d` of Polars is counted from 1970-01-01, a Thursday. |
| groups of a regex that does not match | `captures` is null where the regex does not match; `extract_groups` of Polars is a Struct of nulls. |

## Unlike pandas, as Polars

| What | How it is |
|---|---|
| integers by zero | `floorDivided` and `%` of integers by zero are null, as in Polars; pandas gives 0 or an infinity. |
| NaN and null | NaN is a value and not a null, as in Polars. In pandas a NaN of a float column is what stands for a missing value, so columns that have one are compared with Polars only. |
| casts that lose something | A fraction is dropped toward zero for an integer, as in Polars; a nullable integer column of pandas takes no fraction. |
| the order of a Categorical | A Categorical is in the order of its texts, as in Polars; an ordered one of pandas goes by its categories. |
| `uniqueCount` and nulls | Null is one of the values that `uniqueCount` counts, as in Polars; pandas leaves it out unless told `dropna=False`. |
| `first` and `last` of a null | They give the value in the first or last row, be it null, as in Polars; a group's `first` in pandas looks for one that is not null. |
| null keys in a join | A null key equals nothing, as in Polars and SQL, unless `matchesNulls`; to pandas nulls are equal. |
| the order of a pivot's columns | Columns are in the order their values first come in, as in Polars; pandas sorts them. |
| the number of a weekday | Monday is 1 and Sunday 7, as in ISO 8601 and Polars; in pandas's `dayofweek` Monday is 0. |
| the nanosecond of a time | It is that of the second, as in Polars; in pandas that of the microsecond, which has no millisecond at all. |
| windows without rows | They are left out, as in Polars, unless `includesEmpty`; `resample` of pandas has them. |
| letters that become several | Case changes as Unicode has it, as in Polars: `ﬁ` becomes `FI`, and a final `Σ` `ς`. So it is in pandas with its texts of Python, and not with those of Arrow. |
| nulls after the last value | `interpolated` leaves those before the first and after the last value, as Polars does; pandas fills those after it unless told `limit_area="inside"`. |
| nulls in `valueCounts` | Null is counted as any value, as in Polars; pandas leaves it out unless told `dropna=False`. |
