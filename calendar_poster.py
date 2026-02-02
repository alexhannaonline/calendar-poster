#!/usr/bin/env python3
"""
Generate a printable year-at-a-glance calendar poster with custom events.

Outputs a high-resolution PNG (17280x25920px) sized for 24"x36" poster printing.
"""

import argparse
import calendar
import json
import sys
from datetime import date

import cairo
import holidays
import webcolors


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

CANVAS_WIDTH = 17280   # 1728 points * 10
CANVAS_HEIGHT = 25920  # 2592 points * 10
MARGIN = 1080          # 1.5 inches * 72 dpi * 10
COLUMNS = 14
ROWS = 27

BACKGROUND_COLOR = (1, 1, 1)
WEEKEND_COLOR = (0.95, 0.95, 0.95)
LINE_COLOR = (0, 0, 0)
TEXT_COLOR = (0, 0, 0)

FEDERAL_HOLIDAY_COLOR = "#707070"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def normalize_color(hex_color):
    rgb = webcolors.hex_to_rgb(hex_color)
    return (rgb.red / 255.0, rgb.green / 255.0, rgb.blue / 255.0)


def load_events_config(path):
    """Load custom events from a JSON file. Returns (categories, events) dicts."""
    with open(path) as f:
        data = json.load(f)

    categories = {}
    for name, hex_color in data.get("categories", {}).items():
        categories[name] = normalize_color(hex_color)

    custom_events = {}
    for entry in data.get("events", []):
        date_key = entry["date"]
        category = entry["category"]
        event_name = entry["name"]
        start_year = entry.get("year")
        custom_events.setdefault(date_key, []).append((category, event_name, start_year))

    return categories, custom_events


# ---------------------------------------------------------------------------
# Grid math
# ---------------------------------------------------------------------------

def make_grid_helpers(year):
    """Return helper functions and constants for the year's grid layout."""
    days_in_year = 365 + (1 if calendar.isleap(year) else 0)
    start_day = calendar.weekday(year, 1, 1)

    def calculate_day_of_year(row, col):
        day = row * COLUMNS + col - start_day + 1
        if 1 <= day <= days_in_year:
            return day
        return None

    def get_row_col_from_day(day_of_year):
        if not (1 <= day_of_year <= days_in_year):
            return (None, None)
        index = day_of_year + start_day - 1
        row = index // COLUMNS
        col = index % COLUMNS
        if not (0 <= row < ROWS and 0 <= col < COLUMNS):
            return (None, None)
        return (row, col)

    return days_in_year, start_day, calculate_day_of_year, get_row_col_from_day


def get_day_of_year_first_of_month(year, m):
    """Return the 1-based day-of-year for the 1st of month m."""
    result = 1
    for prior in range(1, m):
        result += calendar.monthrange(year, prior)[1]
    return result


def day_of_year_to_month_day(year, day_of_year):
    """Convert a 1-based day-of-year to (month, day_in_month)."""
    month = 1
    remaining = day_of_year
    while remaining > calendar.monthrange(year, month)[1]:
        remaining -= calendar.monthrange(year, month)[1]
        month += 1
    return month, remaining


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def calculate_letter_font_size(ctx, target_height, letter):
    """Iteratively find a font size so the letter matches target_height."""
    test_size = target_height
    ctx.select_font_face("Helvetica", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    for _ in range(20):
        ctx.set_font_size(test_size)
        extents = ctx.text_extents(letter)
        if abs(extents.height - target_height) < 0.1:
            return test_size
        test_size *= target_height / extents.height
    return test_size


def draw_month_letter_in_cell(ctx, row, col, letter, is_weekend, box_width, box_height):
    x = MARGIN + col * box_width
    y = MARGIN + row * box_height
    letter_color = (1, 1, 1) if is_weekend else WEEKEND_COLOR
    ctx.set_source_rgb(*letter_color)
    font_size = calculate_letter_font_size(ctx, box_height, letter)
    ctx.select_font_face("Helvetica", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(font_size)
    te = ctx.text_extents(letter)
    ctx.move_to(
        x + (box_width - te.width) / 2,
        y + (box_height - te.height) / 2 - te.y_bearing,
    )
    ctx.show_text(letter)


def draw_month_letters_in_next_row(ctx, day_of_year_first, month_abbr, box_width, box_height, get_row_col):
    row1, _ = get_row_col(day_of_year_first)
    if row1 is None:
        return
    new_row = row1 + 1
    if new_row >= ROWS:
        return
    for i, letter in enumerate(month_abbr):
        is_weekend = i in {5, 6, 12, 13}
        draw_month_letter_in_cell(ctx, new_row, i, letter, is_weekend, box_width, box_height)


def add_event_text(ctx, x, y, box_w, box_h, events_list, event_categories, year):
    event_font_size = box_h * 0.12
    line_height = event_font_size * 1.2

    for i, event_data in enumerate(events_list):
        if len(event_data) == 3:
            category, event_text, start_year_str = event_data
        else:
            category, event_text = event_data
            start_year_str = None

        if start_year_str:
            try:
                years_since = year - int(start_year_str)
                event_text = f"{event_text} - {years_since}"
            except ValueError:
                pass

        color = event_categories.get(category, (0, 0, 0))
        ctx.set_source_rgb(*color)
        ctx.select_font_face("Helvetica", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(event_font_size)

        # Word-wrap
        words = event_text.split()
        lines = []
        current_line = words[0]
        for word in words[1:]:
            test_line = current_line + " " + word
            if ctx.text_extents(test_line).width < box_w * 0.9:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word
        lines.append(current_line)

        for j, line_text in enumerate(lines):
            ctx.move_to(x + box_w * 0.1, y + box_h * 0.35 + (i + j) * line_height)
            ctx.show_text(line_text)


# ---------------------------------------------------------------------------
# Main rendering
# ---------------------------------------------------------------------------

def render_calendar(year, event_categories, all_events, output_path):
    box_width = (CANVAS_WIDTH - 2 * MARGIN) / COLUMNS
    box_height = (CANVAS_HEIGHT - 2 * MARGIN) / ROWS
    day_font_size = box_height * 0.15

    days_in_year, start_day, calc_day, get_rc = make_grid_helpers(year)

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, CANVAS_WIDTH, CANVAS_HEIGHT)
    ctx = cairo.Context(surface)

    # Background
    ctx.set_source_rgb(*BACKGROUND_COLOR)
    ctx.rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT)
    ctx.fill()
    ctx.set_line_width(8)
    ctx.set_line_join(cairo.LINE_JOIN_MITER)

    def all_three_same_row(day_first):
        r1, _ = get_rc(day_first)
        r2, _ = get_rc(day_first + 1)
        r3, _ = get_rc(day_first + 2)
        if None in (r1, r2, r3):
            return False
        return r1 == r2 == r3

    # --- Pass 1: grid, day numbers, month letters ---
    month_map = {}
    months_to_push = set()

    for row in range(ROWS):
        for col in range(COLUMNS):
            x = MARGIN + col * box_width
            y = MARGIN + row * box_height
            day_of_year = calc_day(row, col)
            if day_of_year is None:
                continue

            is_weekend = col in {5, 6, 12, 13}
            fill = WEEKEND_COLOR if is_weekend else BACKGROUND_COLOR
            ctx.set_source_rgb(*fill)
            ctx.rectangle(x, y, box_width, box_height)
            ctx.fill()

            current_month, temp_day = day_of_year_to_month_day(year, day_of_year)
            month_map[(row, col)] = current_month

            # Month abbreviation letters
            if temp_day in {1, 2, 3}:
                day_first = day_of_year - (temp_day - 1)
                if all_three_same_row(day_first):
                    abbr = calendar.month_abbr[current_month].upper()
                    draw_month_letter_in_cell(ctx, row, col, abbr[temp_day - 1], is_weekend, box_width, box_height)
                else:
                    months_to_push.add(current_month)

            # Day number
            ctx.set_source_rgb(*TEXT_COLOR)
            ctx.select_font_face("Helvetica", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            ctx.set_font_size(day_font_size)
            ctx.move_to(x + box_width * 0.1, y + box_height * 0.2)
            ctx.show_text(str(temp_day))

            # Year digits in Jan 4-7
            if row == 0 and col in {start_day + 3, start_day + 4, start_day + 5, start_day + 6}:
                digit = str(year)[col - (start_day + 3)]
                digit_color = (1, 1, 1) if is_weekend else WEEKEND_COLOR
                ctx.set_source_rgb(*digit_color)
                fs = calculate_letter_font_size(ctx, box_height, digit)
                ctx.select_font_face("Helvetica", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(fs)
                te = ctx.text_extents(digit)
                ctx.move_to(x + (box_width - te.width) / 2, y + (box_height - te.height) / 2 - te.y_bearing)
                ctx.show_text(digit)

            # Borders
            ctx.set_source_rgb(*LINE_COLOR)

            if row == 0 or calc_day(row - 1, col) is None:
                ctx.set_line_width(12)
                ctx.move_to(x, y); ctx.line_to(x + box_width, y); ctx.stroke()
                ctx.set_line_width(8)
            if row == ROWS - 1 or calc_day(row + 1, col) is None:
                ctx.set_line_width(12)
                ctx.move_to(x, y + box_height); ctx.line_to(x + box_width, y + box_height); ctx.stroke()
                ctx.set_line_width(8)
            if col == 0 or calc_day(row, col - 1) is None:
                ctx.set_line_width(12)
                ctx.move_to(x, y); ctx.line_to(x, y + box_height); ctx.stroke()
                ctx.set_line_width(8)
            if col == COLUMNS - 1 or calc_day(row, col + 1) is None:
                ctx.set_line_width(12)
                ctx.move_to(x + box_width, y); ctx.line_to(x + box_width, y + box_height); ctx.stroke()
                ctx.set_line_width(8)

            # Thicker month borders
            if row > 0 and month_map.get((row - 1, col)) != current_month:
                ctx.set_line_width(12)
                ctx.move_to(x, y); ctx.line_to(x + box_width, y); ctx.stroke()
                ctx.set_line_width(8)
            if col > 0 and month_map.get((row, col - 1)) != current_month:
                ctx.set_line_width(12)
                ctx.move_to(x, y); ctx.line_to(x, y + box_height); ctx.stroke()
                ctx.set_line_width(8)

    # --- Pass 2: pushed month abbreviations ---
    for m in months_to_push:
        day_first = get_day_of_year_first_of_month(year, m)
        abbr = calendar.month_abbr[m].upper()
        draw_month_letters_in_next_row(ctx, day_first, abbr, box_width, box_height, get_rc)

    # --- Pass 3: events ---
    for row in range(ROWS):
        for col in range(COLUMNS):
            x = MARGIN + col * box_width
            y = MARGIN + row * box_height
            day_of_year = calc_day(row, col)
            if day_of_year is None:
                continue
            current_month, temp_day = day_of_year_to_month_day(year, day_of_year)
            date_key = f"{current_month:02d}-{temp_day:02d}"
            if date_key in all_events:
                add_event_text(ctx, x, y, box_width, box_height, all_events[date_key], event_categories, year)

    # Save
    surface.write_to_png(output_path)
    print(f"Calendar saved as {output_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate a printable year-at-a-glance calendar poster.")
    parser.add_argument("--year", type=int, default=date.today().year, help="Year to render (default: current year)")
    parser.add_argument("--events", default="events.json", help="Path to events JSON file (default: events.json)")
    parser.add_argument("--output", default=None, help="Output PNG path (default: calendar_YYYY.png)")
    args = parser.parse_args()

    year = args.year
    output = args.output or f"calendar_{year}.png"

    # Build event categories and events dict
    event_categories = {
        "Federal Holiday": normalize_color(FEDERAL_HOLIDAY_COLOR),
    }
    all_events = {}

    # Federal holidays
    us_holidays = holidays.US(years=year)
    for holiday_date, name in us_holidays.items():
        if name == "Columbus Day":
            name = "Indigenous Peoples' Day"
        all_events.setdefault(holiday_date.strftime("%m-%d"), []).append(("Federal Holiday", name))

    # Custom events from file
    try:
        custom_categories, custom_events = load_events_config(args.events)
        event_categories.update(custom_categories)
        for date_key, event_list in custom_events.items():
            for event in event_list:
                all_events.setdefault(date_key, []).append(event)
    except FileNotFoundError:
        print(f"Note: Events file '{args.events}' not found. Generating with federal holidays only.")
    except json.JSONDecodeError as e:
        print(f"Error: Could not parse '{args.events}': {e}", file=sys.stderr)
        sys.exit(1)

    render_calendar(year, event_categories, all_events, output)


if __name__ == "__main__":
    main()
