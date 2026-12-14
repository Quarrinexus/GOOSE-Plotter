<img src="src/goose_plotter/icon.png" alt="The GOOSE Plotter goose" width="160">

# GOOSE Plotter

GOOSE, the **G**raphical **O**scillation **O**bservation **S**oftware
**E**nvironment: an interactive Tk window for plotting columns from delimited text data files
(`.txt`, `.text`, `.csv`, `.tsv`, `.dat`). The preamble, header line and
delimiter are detected automatically.

## Install

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
   On Linux and macOS:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
   On Windows, in PowerShell:
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
   Then close and reopen the terminal so the `uv` command is found.
2. Install GOOSE Plotter. This needs [Git](https://git-scm.com/downloads)
   (on Windows, [Git for Windows](https://git-scm.com/download/win)):
   ```bash
   uv tool install git+https://github.com/Quarrinexus/GOOSE-Plotter.git
   ```
   Without Git, install it from GitHub's ZIP instead:
   ```bash
   uv tool install https://github.com/Quarrinexus/GOOSE-Plotter/archive/refs/heads/master.zip
   ```
   Either way uv downloads Python 3.15 (Tk included) if it's needed, and
   the dependencies, into a place of their own.
3. Run it, from any folder:
   ```bash
   goose-plotter
   ```
   If the command isn't found, run `uv tool update-shell` and open a new
   terminal.

4. Optionally, add it to your app menu (with its icon), so it starts
   without a terminal:
   ```bash
   goose-plotter --install-desktop
   ```
   On Linux this writes `~/.local/share/applications/goose-plotter.desktop`
   and icons under `~/.local/share/icons/hicolor`; on macOS
   `~/Applications/GOOSE Plotter.app`; on Windows a Start Menu shortcut,
   `GOOSE Plotter`. The launcher starts the copy you ran this from, so run
   it again after reinstalling from scratch.

`uv tool uninstall goose-plotter` removes it (delete the launcher above
too, if you made one).

### From a copy of the code

To change the code, or run it without installing, clone it and use
`uv run` from the project folder; the first run sets up `.venv`:

```bash
git clone https://github.com/Quarrinexus/GOOSE-Plotter.git
cd GOOSE-Plotter
uv run goose-plotter
```

## Update

Installed with `uv tool install` (either way above), GOOSE Plotter updates
itself: a few seconds after it starts it looks on GitHub for anything
newer (with Git, any new commit; from the ZIP, a new version number), and
if there is, installs it with uv in the background, saying so under the
controls. The new copy is used from the next start. On Windows, where a
running program's files can't be replaced, it's installed as GOOSE Plotter
closes. Offline, nothing is said. **Update by itself** and **Check now**
under Files turn this off and check by hand. A copy of the code (below)
isn't updated this way.

To update by hand, if you installed it with Git:

```bash
uv tool upgrade goose-plotter
```

If you installed it from the ZIP, run the same install again with
`--reinstall`:

```bash
uv tool install --reinstall https://github.com/Quarrinexus/GOOSE-Plotter/archive/refs/heads/master.zip
```

In a copy of the code, `git pull`; the next `uv run goose-plotter` picks up
the new code, and any new dependencies, by itself.

Your settings (`~/.config/goose-plotter/settings.json`; on Windows
`C:\Users\<you>\.config\goose-plotter\settings.json`) and each data
folder's `goose-plotter.json` profile are kept apart from the program, so
updating keeps them.

## Use

At the top of the controls column, **Files** opens to the folders, Data
format and sessions (it starts closed once both folders are chosen). Under
it Dataset, the Lines list and the axes are always shown, and the rest is in
three tabs: **Process** (everything done to each line, in order: cut,
despiked, background subtracted, smoothed, fitted, its FFT or derivative),
**Linking** (Linked data) and **Measure** (reading numbers off the plot).
If the selected line can't be drawn (a bad function, a
file that won't load, a smoothing window that's too big), the reason shows
in red under the Y axis until it's fixed or another line is selected.
Other messages show above the buttons at the bottom of the column: green
ones (Saved ..., Undone) clear after 10 seconds, red ones stay until the
next message, and instructions for a pick under way (Click the panel ...)
stay until it's done or cancelled.

- **Data / Output folder** (under Files): choose with Browse...; both are
  remembered in `~/.config/goose-plotter/settings.json` (see Windows above).
- **Updates** (under Files): **Update by itself** (on to start with) looks
  for a newer GOOSE Plotter at each start and installs it (see Update);
  **Check now** looks straight away and says what it found.
- **Data format...** (under Files): set the delimiter, column-name line and
  first data line by hand, with a preview. Opens by itself when a file's layout
  can't be detected. Saved for the whole data folder in its profile.
- **Dataset, X axis, Y axis**: any column against any other, sample columns
  (`M006_AH`, `M011_AH_Loss`, ...) included. Changing a control redraws.
- **Function**: under each axis, e.g. `1/x`, `exp(y)`, `log10(x)`; numpy's usual
  functions plus `pi` and `e`. Enter applies.
- **Steps** (Process tab): each line has its own list of steps, done top to
  bottom on the plotted x and y (after their functions). **Add step** puts a
  step after the chosen one; **drag** a step up or down the list to change
  the order; **Remove** (or Delete, after clicking the list) deletes the
  chosen one (and any picked with it, see below), and unticking **On** leaves
  it out without losing its settings (it shows greyed, "(off)"). A step of
  any kind can be used any number of times, e.g. a Fit residual, a
  Smooth, then another Fit residual. The chosen step's settings show under the
  list. The kinds:
  - **Cut**: cuts one x range out of the line (a glitch, a parked
    stretch), leaving a gap: type x ... to ... and press Enter, or **Pick**
    it by dragging across the plot, which replaces the range there was.
    It's in the plotted x, and a blank end means no limit, so to look at
    only part of a sweep, cut out each side of it with a Cut step of its
    own (up to the start, and from the end). Clear both boxes and press
    Enter to cut nothing. Everything after the cut sees only what's left:
    an FFT of what's left has its resolution, 1 / (the width it spans). To
    only zoom in, without cutting anything, type a range in the axes editor
    instead.
  - **Despike**: turns isolated glitches into gaps and leaves every other
    point as it is: a point is a spike when it's more than **Threshold**
    times the local spread (the median absolute deviation, as a standard
    deviation) away from the median of the **Window** points around it,
    taken in the order they were recorded (a Hampel filter). The number
    removed shows under the boxes. Put it before a Fit residual so spikes can't
    pull the fit. A spike wider than about half the window isn't caught;
    widen the window. A spike on a very steep part of a line can be missed
    too, as the slope counts as spread; lower the Threshold, or cut it out.
  - **Fit residual**: fits a polynomial of the chosen **Polynomial
    degree** (5 to start with) to the line as it is at that step, against
    the plotted x (so in 1/B with a `1/x` function), and takes it off,
    leaving the residual (data minus fit): the oscillations, for the steps
    after it. The legend and y label mark it with "−".
  - **Smooth**: moving average, median or Savitzky–Golay (with its
    polynomial order) over a window of points, taken in the order they were
    recorded; SG needs an odd window. Or set the window in **x units**: the
    plotted x, so with a `1/x` function on the field the window is in 1/B.
    Each point then uses the unbroken run of rows around it whose x is
    within half the window of its own, so separate sweeps aren't mixed, and
    SG becomes a polynomial fit in x, right for unevenly spaced points. To
    see raw and smoothed together, copy the line with + and smooth the
    copy; the legend tells them apart.
  - **Fit curve**: fits a polynomial, or a function of your own, to the
    line as it is at that step and draws it over the line, dashed, in a
    colour of its own and with its own legend entry ("fit: ..."). It
    leaves the line as it was, so it usually goes last: e.g. Cut, Fit
    residual, Smooth, then Fit curve `A * sin(B * x + C) + D` to the
    oscillation left. A Fit curve isn't drawn while an FFT or Derivative
    after it is on, being in the data's units.
    If its fit fails, the reason shows in red and the line is still drawn.
    Tick **Show only fit** to draw the fit instead of the data: the line
    then *is* its fit, in its FFT and Measure too, and the steps after it
    work on the fit. **Make fit new line** moves the fit to a line of its
    own under this one (a copy of it, with its steps up to the fit and Show
    only fit ticked, dashed), and this line goes back to its data; the new
    line is styled, named and linked like any other.

  **Fit Results**, beside Advanced Fitting, opens a window with what the
  chosen fit found: the points fitted, R squared, the RMS and largest
  residual, and the parameters (a polynomial's coefficients in x, highest
  power first), each with its standard error, plus adjusted R squared and
  the residual standard error. **Copy** copies the text; **Export** writes the numbers to a CSV.

  Fit residual and Fit curve have **Advanced Fitting**: tick it to fit a
  function of your own instead of the polynomial. Greyed out, the **y =**
  box shows the polynomial that Polynomial degree fits (`A*x**5 + B*x**4 +
  ... + F`), and ticking starts you from it. Type a function of x there,
  with capital letters for the unknowns, e.g. `A * sin(B * x) + C` or `A +
  B / x`. Write `*` for every product (`A sin(x)` is refused); `^` or `**`
  is a power, and the Function boxes' functions (`exp`, `log`, `sin`, ...)
  and `pi` work. Every unknown starts at 1 unless **Start** gives it a
  value, e.g. `B=314, C=0`; a frequency or decay rate needs one close to the
  answer, or the fit settles on the wrong one. Untick it to go back to the polynomial; the function is kept
  for when it's ticked again. For a high-degree polynomial leave it
  unticked: typed out as powers of x, degree 15 or more can't be fitted as
  precisely as Polynomial degree fits it.

  - **FFT**: the line becomes its spectrum, against its plotted x, so
    with `1/x` on the field it's in F (T); amplitude is in y's units.
    **Window** (Hann or none), **Padding** (zero-padding, for smoother
    peaks) and **F max** (blank: all) are the step's own; the title gives
    the frequency resolution, ΔF = 1 / (x range), and the editor shows it
    too. The steps after it work on the spectrum, in F: a **Cut** there
    cuts out a stretch of frequency (Pick works on the spectrum), a Fit
    curve fits a peak, a Smooth smooths it.
  - **Derivative**: the line becomes dy/dx or d²y/dx² (**Order**: First
    or Second) against its plotted x. As the rows jitter and double back
    in x, it's first averaged onto an even grid in x, and each point's
    derivative is read off a Savitzky–Golay fit over **Window** grid
    points around it (odd; 51 to start). Derivatives magnify noise, the
    second much more than the first, so widen the window until the curve
    is steady; a jump in the data shows as a spike. A derivative can
    follow an FFT, and steps can follow it.

  An FFT or Derivative goes on every line in the panel, as a panel shows
  one kind of x, and turns the panel into the spectrum or derivative:
  typed ranges and titles go, as they were in the old units (Ctrl+Z
  brings them back). Remove the step to see the data again. Fit curves
  before it aren't drawn, being in the data's units. To see the data and
  its FFT side by side, add a panel with **Layout** (a new panel copies the
  selected one), link it to the data panel (see Links below) with
  **Steps** ticked, and add the FFT there. A link shares only the steps
  *before* an FFT or Derivative: change the smoothing on either and both
  redraw, while the FFT, and anything after it, stays the FFT panel's
  own. A Cut before the FFT is in the data's x, so pick it on the data
  panel, or type it.

  **Picking several steps**: Ctrl+click adds a step to the one chosen (or
  takes it out again), Shift+click picks every step from the chosen one to
  the one clicked, and Ctrl+A, after clicking the list, picks them all. The
  settings shown are the last clicked one's. **Remove** (or Delete) removes
  every picked step, **On** turns them all on or off, and Copy and Save
  steps as recipe take just those.

  **Copy** and **Paste** (under Add step; Ctrl+Shift+C and Ctrl+Shift+V)
  reuse steps: Copy remembers the picked steps, and Paste puts them after
  the chosen step of the selected line, as Add step would, on any line,
  panel or plot tab, and picks them (so Remove takes them back out). To
  copy a line's whole processing, Ctrl+A the list first. With more than
  one line in the panel, Paste asks whether it's for this line or every
  line in the panel. Cut ranges and x-unit smoothing windows are in the
  plotted x, so pasted onto a line with another x (or x function) they're
  left out, as they are when x changes; the rest (degree, method, a fit
  function, ...) comes along. One Ctrl+Z undoes a paste.

  **Recipes** keeps a list of steps by name, in the data folder's
  `goose-plotter.json`, so any line in any session can have it: **Save steps
  as recipe...** names the picked steps, choosing a recipe puts its steps
  after the chosen step, as Paste does (**Apply to every line** on all of
  the panel's lines),
  and **Delete recipe** forgets one. Saving under a name that's taken
  replaces that recipe; Ctrl+Z straight after a save or a delete puts the
  recipes back as they were. A recipe remembers the x it was made on
  and keeps its cut ranges only on a line with the same x, as Paste does.
- **Line editor**: the box under + and -, which shows the selected line's
  look, opens it. **Colour** (drag in the field and the brightness strip;
  **Automatic** goes back to the colour map's; **Colour Maps** picks the map
  automatic colours come from, for every panel and remembered in
  `settings.json`: Classic (the default) is the profile's sample colours,
  else a fixed palette; nanoanalysis bright, muted or hazy (from
  [nanoanalysis_cm](https://github.com/igtz-hub/nanoanalysis_cm), each taken
  from its blue round to its green), viridis,
  plasma or coolwarm spread a panel's lines evenly from one end of the map
  to the other; tab10 takes its ten colours in turn. Every line and fit curve
  gets its own), **Line**
  (Solid to start with; None leaves only the markers),
  **Width** (**Auto** undoes a set width), **Marker** with its **Size**
  (for any marker but None; **Auto** is 3), and **Name in the
  legend**, also shown in the Lines list: the box shows the automatic name
  until you change it; clear it to leave the line out of the legend, and
  **Auto** goes back to the automatic name (mathtext works; Enter applies). Everything else applies as you click, keeps the zoom, and
  follows whichever line is selected.
- **Axes editor**: the small plot button right of ⇅ opens it, for the selected
  panel (it follows the selection). Type an x or y range (**from** /
  **to**, Enter applies) in the plotted units, so in 1/B with a `1/x`
  function; leave an end blank to let it follow the data. **Use current
  view** fills the boxes from what the panel shows, e.g. after zooming, to
  pin it. A range is cleared when what's on its axis changes (another column
  or function), and ⇅ swaps the x and y ranges. **Title**, **x label** and
  **y label** show the panel's automatic text until you change it, which
  then replaces it (matplotlib mathtext like `$B$ (T)` works); clear a box
  to leave that text off, and **Auto** goes back to the automatic one. Left
  automatic, a text follows the data; one you've typed (or cleared) stays
  when the data changes, so update it with it. **Legend**: Auto shows one for two or more lines, Off hides it,
  and a position (a corner, or Outside right of the panel) shows it there
  even for one line. **Grid**: **show** Off, Major (the default) or Major +
  minor (fainter lines between the major ones), on **axis** Both, x only or
  y only, in **style** Solid, Dashed or Dotted. Legend and Grid apply as you
  click. **Ticks**: **Point inward** turns every panel's tick marks to point
  into the plot instead of out (off to start with); it's a preference for
  all panels, kept in `settings.json` until you untick it.
- **Links** (Linking tab): **Link...** then click another panel, and the
  two are linked: they share their lines' settings, line by line (the
  selected panel, and any panels linked to it, take the other's number of
  lines; the status line says if some went, and Ctrl+Z brings them back).
  Each link is its own thing: a panel
  linked to panels 1 and 3 has a tab for each link, **Panel 1** and **Panel
  3**, which scroll sideways if there are too many, and the chosen link's
  panel gets a heavier dashed frame. The chosen link's **Sync** boxes say
  what it shares: **Dataset**, **X axis**, **X function**, **Y axis**, **Y
  function**, **Colour** and **Line style** (line, width, marker and its
  size) are ticked to start with; **Steps** (the list up to any FFT or
  Derivative, in its order; what follows one is each panel's own) isn't.
  The link is the same seen from either panel: panel 1's **Panel 2** tab
  shows the ticks of panel 2's **Panel 1** tab. So e.g. one panel shows the
  raw data, a linked one the same data with the background subtracted, and
  another that smoothed; or untick Y axis to plot another column against
  the same x. Ticking a box sends the selected panel's setting across.
  Settings go on along chains of links, each link passing on what it
  shares: with 1 linked to 2 (sharing the axes) and 2 to its FFT in 3, a new
  Y axis in 1 reaches 2 and then the FFT, while 2's steps stay its own
  and still reach the FFT. A frozen link stops them. Adding or removing a line, though, happens in every
  panel joined through links, so lines stay paired. Cut ranges and x-unit
  windows only cross between panels with the same x. Axis ranges and zoom
  stay each panel's own. **Unlink** removes the chosen link, and
  **Freeze** pauses it, sharing nothing either way until **Unfreeze**, which
  sends the selected panel's settings across, carrying over what changed
  while it was frozen; the panel's other links carry on.
- **Measure** (Measure tab): reads numbers off the selected line as it's
  drawn (after its functions and steps, and as an FFT or
  derivative on those panels), in the plotted units, and changes nothing.
  - **Region**: an x range typed, or dragged with **Pick**, shaded on the
    plot; blank is the whole line, **Clear** goes back to it.
  - **Readout**: the line's **Max** and **Min** (x and y), **Peak to peak**,
    **Mean** and number of **Points** in the region. On a spectrum the max is
    refined with a parabola through its top three points, finer than one bin.
    **Mark the max and min on the plot** shows where they are.
  - **Points**: **Read points**, then click near the line: each click snaps
    to the nearest drawn point, keeping the last two, with dx, dy and 1/dx
    between them (on 1/B, 1/dx between neighbouring peaks is the frequency
    F, to check against the FFT). Esc stops.
  - **Peaks** (a line whose last FFT or Derivative is an FFT): up to so
    many peaks in the region, highest first,
    above a percentage of the highest, each refined like the max; **Mark
    the peaks on the plot** labels them.
  - **Marks in saved figures** keeps the marks in what Save figure writes
    (they're left out otherwise); **Copy** puts the readout on the clipboard
    as tab-separated text, and **Export CSV** writes it to a file.

  The region, points and settings are the panel's own, saved in sessions
  and undoable. They're in the plotted units, so changing x or its function
  clears the region and points, and changing y clears the points.
- The controls column scrolls (mouse wheel or its scrollbar) when it's taller
  than the window.
- **Lines**: + copies the selected line, - removes it. Each line has its own
  dataset, axes and functions; click a line in the list or on the plot to edit
  it.
- **Plots**: the tabs above the plot, left of the toolbar, each hold a plot
  of their own (layout, panels, lines, links, the name to save under and
  its undo step); **+** makes a new, empty one, and **×** closes one
  (Ctrl+Z straight after opens it again, as it was). The
  data folder and the controls' tab are shared. Save session and Open
  session work on the plot shown. Switching resets the zoom.
- **Layout** (the four-pane button on the bar above the plot, left of the
  toolbar's): the plot is rows of panels, and each row can hold its own
  number of them, e.g. one wide data panel over its FFT and derivative.
  Hover the grid and click for an even grid of rows x columns; under it,
  **-** and **+** set each row's number of panels, and **Add row** /
  **Remove row** add one like the last or take the last away. Changes apply
  as they're made, a new panel copying the selected one, and Ctrl+Z
  undoes everything done in one opening of the window at once. Click a
  panel to select it.
- **Sizes**: drag the gap between two rows, or between two panels in a row,
  to share their room differently (the pointer turns into a double arrow
  over a gap); double-click a gap to make that pair even again, and **Even
  sizes** in the Layout window evens everything. One drag is one Ctrl+Z.
  Sizes are kept with the plot and in sessions; changing a row's number of
  panels evens that row's widths.
- **Delete panel** (the button beside Layout): deletes the selected panel.
  Its row closes up, the panels after it in the row moving back one place,
  and the row goes if it was its last panel. An FFT or derivative panel of
  the deleted one keeps its lines, unlinked. Ctrl+Z brings it back. There's
  always at least one panel.
- **⇅** (beside the X and Y axis boxes): swaps x and y, functions included, for
  every line in the panel.
- **Save figure**: writes to the output folder, named after the plot (e.g.
  `run_005_M006_AH_vs_1-over-Norminal_FIeld.png`) unless you type a name in
  Save as. No extension means `.png`; `.pdf`, `.svg` etc. also work. If a
  file of that name is already there, it asks before replacing it. Ticking
  **Don't ask me again** there stops the question; to bring it back, delete
  the `"overwrite_without_asking"` line from `settings.json`.
- **Saving Options** (beside Save figure): how Save figure writes the file. **Size**
  is **As on screen** (the default) or **Custom**, a **Width** and
  **Height** in inches or cm, e.g. a journal's column width; text keeps its
  point size, so a small figure has relatively larger labels. **DPI** (200
  to start) sets the resolution of PNGs and the like, with the size in
  pixels shown beside it (PDF and SVG stay sharp at any DPI). **Transparent**
  leaves out the white background. They're kept in `settings.json`, for
  every figure until changed.
- **Open session... / Save session...** (under Files): a session
  is a `.json` file holding the layout and every panel and line, with its
  steps, links, ranges, labels and styles, plus the data folder and a
  typed Save as name. Opening one switches to its data folder if that's
  still there. The data itself isn't in it, only which files to read. Only
  sessions saved by this version open; one from an older version is
  refused, with a message saying so.

### Keyboard

| Key | Does |
|---|---|
| Ctrl+S | Save figure (Enter in Save as does too) |
| Ctrl+Z | undo the last change (one step, for now) |
| Ctrl+D | copy the selected line (+) |
| Delete | remove the selected line (-), or the chosen step after clicking the step list |
| Up / Down | select the previous / next line |
| Ctrl+arrow keys | select the panel beside the selected one |
| Esc | stop picking a range or a panel |

Delete and the arrow keys are left alone while you type in a box; click
the plot to get out of it.

## Profiles

A `goose-plotter.json` in the data folder tells the plotter about that folder's
columns. Everything in it is optional; without one, columns show under their
raw names. See [examples/goose-plotter.json](examples/goose-plotter.json).

```json
{
  "labels":   {"Norminal_FIeld": "$B$  (T)", "AH": "capacitance (bridge units)"},
  "units":    {"Norminal_FIeld": "T", "AH": "bridge units"},
  "samples":  {"M006": "#2a78d6", "M011": "#eb6834"},
  "defaults": {"x": "Norminal_FIeld", "y": "M006_AH"}
}
```

- **labels**: axis label per column (matplotlib mathtext like `$B$` works).
- **units**: shown beside the column in the X and Y lists.
- A key in labels or units also matches sample columns: `AH` covers `M006_AH`
  and `M011_AH`, labelled "M006 capacitance ...".
- **samples**: colour for each sample's lines, with the Classic colour map; a column belongs to a sample if
  it starts with its name and `_`.
- **defaults**: the axes a new line starts on.
- **format**: written by Data format...; lines count from 1, `header_line` 0
  means no column names, `delimiter` is `tab`, `comma`, `semicolon`,
  `whitespace` or the character itself. Leave it out to detect automatically.

## License

MIT; see [LICENSE](LICENSE).
