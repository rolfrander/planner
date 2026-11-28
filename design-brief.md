# Design brief: Meetup date planner

Please design a clean, modern look for a small single-page web app. Deliver **one `index.html` with all CSS in a `<style>` block**. No frameworks, CSS libraries, build step or JavaScript (the behavior exists already, see "Integration"). Google Fonts are fine.

## What the app does

Friends use it to agree on a meetup date within the next 6 weeks. No login: everyone opens the same page, types their name, and marks each day **No** (the default), **Maybe** or **Yes**. Clicking a day cycles No → Maybe → Yes → No. Votes update live on all open pages. Below the calendar, a ranked list shows the best dates and who said yes or maybe.

Typical use: on a phone or laptop, enter name once, tap a few dates, check the list. Usually 3–15 participants.

## Visual elements

### 1. Name field
A text input ("Your name", max 50 chars) at the top. It should feel like the obvious first step.

### 2. Calendar
- Month-style grid, **7 columns, Monday leftmost**, headings Mon–Sun. 6–7 week rows, starting on the Monday of the current week, so some leading and trailing days fall outside the 6-week window.
- Each cell shows the **day number** ("14"; with month on the 1st and the first cell: "1 Dec") and a **count** of people who said yes or maybe ("3 can").
- **The user's own vote is the cell's main color**: No = red, Maybe = orange/amber, Yes = green. Easy to tell apart at a glance, ideally also for color-blind users (vary lightness, not just hue). Softer modern shades are welcome.
- **Days outside the window**: muted, not clickable, no count.
- **Weekend separator**: a clearly visible vertical line between Friday and Saturday, through the heading row too.
- **Month boundary**: a clearly visible stepped line, left of the 1st and above the first 7 days of the new month, distinguishable from the weekend line. (No per-month background tint: the background shows the vote.)
- Clickable cells: pointer cursor, hover/press state, comfortable tap targets on phones.

### 3. Best dates list
- Heading "Best dates", ordered list of up to 10 dates, best first.
- Each item: the date in bold ("Tue 1 Dec"), then "Yes: Ann, Bob" and "Maybe: Carl" lines (each only if non-empty).
- Cards, ranked badges or similar are fine. Echoing the green/orange calendar colors for Yes/Maybe would be nice.

## Layout and style

- Phone (~360px) to desktop. On a phone the calendar fits the width with no horizontal scrolling; on a wide screen the list may sit beside it.
- Modern, friendly, uncluttered. Light theme required; dark mode via `prefers-color-scheme` is a bonus.
- No images or icons needed. A title like "When can we meet?" is fine.

## Integration (must keep, or the app breaks)

An existing script generates the content. Keep exactly these elements and ids, with the script tag at the end of `<body>`:

```html
<input id="name" placeholder="Your name" maxlength="50">
<table id="cal"></table>
<ol id="best"></ol>
<script src="dist/main.js"></script>
```

You may wrap them in containers and add static elements (title, headings, help text, legend).

The script fills them with this markup. Tags and classes are fixed; style through CSS only:

```html
<!-- #cal -->
<thead><tr><th>Mon</th> … <th>Sun</th></tr></thead>
<tbody>
  <tr>
    <td class="out">23 Nov</td>                          <!-- outside window -->
    <td class="v0"><b>28</b><br><small>0 can</small></td> <!-- my vote No -->
    <td class="v1"><b>29</b><br><small>2 can</small></td> <!-- my vote Maybe -->
    <td class="v2 ml mt"><b>1 Dec</b><br><small>3 can</small></td> <!-- my vote Yes -->
    …
  </tr>
  …
</tbody>

<!-- #best -->
<li><b>Tue 1 Dec</b><div>Yes: Ann, Bob</div><div>Maybe: Carl</div></li>
```

Classes on `<td>`:

| class | meaning |
|---|---|
| `v0` / `v1` / `v2` | my vote: No / Maybe / Yes |
| `out` | outside the window, not clickable |
| `ml` | 1st of a month, not a Monday: month line on its **left** |
| `mt` | first 7 days of a month, not in the top row: month line on its **top** |

The weekend separator is the left edge of the 6th column (`td:nth-child(6)`, `th:nth-child(6)`). A cell can have several classes (e.g. `v2 ml mt`); on a Saturday that is also `ml`, the month line wins.

The table is rebuilt on every update, so don't rely on transitions between states. Hover and active states are fine.

If you'd change the markup (e.g. the "Yes:"/"Maybe:" prefixes or `<br>` in cells), list the changes separately and don't depend on them in the CSS.
