// db-benchmark's queries for Microsoft.Data.Analysis, those that it has the
// operations for: it groups by one column, and has no median, deviation,
// correlation or places in a group.
//
//     benchmarks DATA SUITE QUERY RUNS
using System.Diagnostics;
using System.Globalization;
using Microsoft.Data.Analysis;

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
var (data, suite, name, runs) = (args[0], args[1], args[2], int.Parse(args[3]));
var rows = suite[(suite.IndexOf('-') + 1)..];
var query = suite.StartsWith("groupby") ? GroupBy() : Join();

DataFrame? made = null;
for (var run = 0; run < runs; run++)
{
    made = null;
    GC.Collect();
    var watch = Stopwatch.StartNew();
    made = query();
    Console.WriteLine($"seconds {watch.Elapsed.TotalSeconds}");
}

Console.WriteLine($"rows {made!.Rows.Count}");
foreach (var column in made.Columns)
{
    if (column.IsNumericColumn())
    {
        double sum = 0;
        for (long row = 0; row < column.Length; row++)
        {
            sum += column[row] is { } value ? Convert.ToDouble(value) : 0;
        }

        Console.WriteLine($"sum {column.Name} {sum:R}");
    }
}

Func<DataFrame> GroupBy()
{
    var (text, whole) = (typeof(string), typeof(int));
    var x = Read($"G1_{rows}_1e2_0_0.csv", [text, text, text, whole, whole, whole, whole, whole, typeof(double)]);
    // The sums are of the column's type, and those of v1 and v2 are past none of it.
    return name switch
    {
        "1" => () => x.GroupBy("id1").Sum("v1"),
        "3" => () => Beside(x.GroupBy("id3").Sum("v1"), x.GroupBy("id3").Mean("v3")),
        "4" => () => x.GroupBy("id4").Mean("v1", "v2", "v3"),
        "5" => () => x.GroupBy("id6").Sum("v1", "v2", "v3"),
        "7" => () =>
        {
            var both = Beside(x.GroupBy("id3").Max("v1"), x.GroupBy("id3").Min("v2"));
            var range = both.Columns["v1"] - both.Columns["v2"];
            range.SetName("range");
            return new DataFrame(both.Columns["id3"], range);
        },
        _ => throw new NotSupportedException($"groupby {name}"),
    };
}

Func<DataFrame> Join()
{
    var size = double.Parse(rows, NumberStyles.Float);
    var count = name switch { "1" => size / 1e6, "5" => size, _ => size / 1e3 };
    var x = Read($"J1_{rows}_NA_0_0.csv", Types(3));
    var keys = name switch { "1" => 1, "5" => 3, _ => 2 };
    var y = Read($"J1_{rows}_1e{(int)Math.Round(Math.Log10(count))}_0_0.csv", Types(keys));
    var on = name switch { "1" => "id1", "4" => "id5", "5" => "id3", _ => "id2" };
    return () => x.Merge(y, [on], [on], joinAlgorithm: name == "3" ? JoinAlgorithm.Left : JoinAlgorithm.Inner);
}

static Type[] Types(int keys) =>
    [.. Enumerable.Repeat(typeof(int), keys), .. Enumerable.Repeat(typeof(string), keys), typeof(float)];

DataFrame Read(string file, Type[] types) => DataFrame.LoadCsv(Path.Combine(data, file), dataTypes: types);

// Both have the groups in the order of their first rows.
static DataFrame Beside(DataFrame a, DataFrame b) => new(a.Columns.Concat(b.Columns.Skip(1)));
