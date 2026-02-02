# Calendar Poster

Generate a printable year-at-a-glance calendar poster with your own special dates marked on it. The output is a high-resolution PNG sized for **24" x 36"** poster printing.

![Example calendar output](example_calendar.png)

## Install

You need the [Cairo](https://www.cairographics.org/) graphics library installed on your system:

```bash
# macOS
brew install cairo

# Ubuntu / Debian
sudo apt install libcairo2-dev

# Fedora
sudo dnf install cairo-devel
```

Then install the Python dependencies:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python calendar_poster.py --year 2026
```

Options:

| Flag | Default | Description |
|------|---------|-------------|
| `--year` | Current year | Year to render |
| `--events` | `events.json` | Path to your events config file |
| `--output` | `calendar_YYYY.png` | Output file path |

US federal holidays are included automatically.

## Adding your dates

1. Copy the example config:
   ```bash
   cp events.example.json events.json
   ```

2. Edit `events.json` with your own dates:

```json
{
  "categories": {
    "Birthday": "#707070",
    "Anniversary": "#5F8575",
    "Personal": "#9d83ab"
  },
  "events": [
    {"date": "03-15", "category": "Birthday", "name": "Jamie", "year": "1990"},
    {"date": "07-04", "category": "Personal", "name": "Adopted the dog", "year": "2021"},
    {"date": "09-20", "category": "Anniversary", "name": "Wedding Anniversary", "year": "2018"}
  ]
}
```

- **`categories`** maps a category name to a hex color.
- **`events`** is a list of dates. Each entry needs `date` (MM-DD), `category`, and `name`. The optional `year` field displays how many years ago the event started (e.g. "Jamie - 36" for a 1990 birthday on a 2026 calendar).

## Choosing colors

Use a hex color picker to find colors you like for your categories:

- [HTMLColorCodes.com Picker](https://htmlcolorcodes.com/color-picker/)

## Printing

Order a **24" x 36"** poster on standard heavyweight matte paper with lamination from a print shop (e.g. Staples). The image includes its own border/margin, so print at exactly 24" x 36" with no additional border or trimming needed.

The laminate finish lets you write on it with dry-erase markers -- mark off days, add notes, etc.

## License

MIT
