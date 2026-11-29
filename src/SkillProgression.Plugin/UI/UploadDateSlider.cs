using System;
using System.Globalization;
using System.Threading.Tasks;
using Reactive;
using Reactive.BeatSaber.Components;
using Reactive.Yoga;
using UnityEngine;

namespace SkillProgression.Plugin.UI;

/// <summary>
/// Upload date filter (D-070), shared by Training and Explore: far left = any date, then one step per month from June
/// 2018 (the first BeatSaver uploads are May 2018) to the current month. Only maps first uploaded on or after the 1st of
/// the chosen month (UTC) are recommended.
/// </summary>
internal sealed class UploadDateSlider : ReactiveComponent
{
    private static readonly DateTime First = new(2018, 6, 1, 0, 0, 0, DateTimeKind.Utc);
    /// <summary>Dragging fires every step: the lists only reload once the slider has rested this long.</summary>
    private const int SettleMs = 400;
    /// <summary>
    /// A constant, not a constructor argument: Reactive builds a component in its base constructor, before a derived
    /// constructor's fields are set (the first version was built 0 wide, its label over the row; see ProgressBar).
    /// </summary>
    private const float Width = 56f;

    private BsSlider? _slider;
    private bool _setting;
    private int _version;

    /// <summary>Raised with the chosen cutoff (null = any date) once the slider settles.</summary>
    public Action<DateTime?>? OnChanged { get; set; }

    /// <summary>Shows a saved cutoff without raising <see cref="OnChanged"/>.</summary>
    public void Set(DateTime? since)
    {
        if (_slider == null) return;
        var step = since is DateTime s ? Math.Max(1, Math.Min(Steps, Months(s) + 1)) : 0;
        if (Mathf.RoundToInt(_slider.Value) == step) return;
        _setting = true;
        try { _slider.Value = step; }
        finally { _setting = false; }
    }

    private static int Steps => Months(DateTime.UtcNow) + 1;

    private static int Months(DateTime d) => (d.Year - First.Year) * 12 + d.Month - First.Month;

    private static DateTime? Since(int step) => step <= 0 ? null : First.AddMonths(step - 1);

    private static string Label(float v) => Since(Mathf.RoundToInt(v)) is DateTime d
        ? "Uploaded since " + d.ToString("MMM yyyy", CultureInfo.InvariantCulture)
        : "Any upload date";

    private async void Changed(float v)
    {
        if (_setting) return;
        var version = ++_version;
        await Task.Delay(SettleMs);
        if (version == _version) OnChanged?.Invoke(Since(Mathf.RoundToInt(v)));
    }

    protected override GameObject Construct()
    {
        return new BsSlider
        {
            FlexItem = { Size = new() { x = Width.pt, y = 5.pt } },
            MinValue = 0f, MaxValue = Steps, ValueStep = 1f, Value = 0f,
            ValueFormatter = Label,
            OnValueChanged = Changed,
        }.Bind(ref _slider).Use();
    }
}
