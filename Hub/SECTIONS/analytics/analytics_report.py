"""One-page local PDF reports. Does not modify the analytics CSV."""
from collections import Counter
from datetime import datetime
from io import BytesIO
import os
from pathlib import Path
import uuid

from SECTIONS.analytics.analytics import category_counts


def summarize_sessions(sessions):
    games = {}
    dates = []
    invalid_durations = 0
    for session in sessions:
        name = str(session.get('Game Name') or 'Unknown Game')
        try:
            seconds = int(session.get('Duration Seconds', 0))
            if seconds < 0:
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            seconds = 0
            invalid_durations += 1
        item = games.setdefault(name, {'sessions': 0, 'seconds': 0})
        item['sessions'] += 1
        item['seconds'] += seconds
        try:
            dates.append(datetime.strptime(session.get('Start Time', ''), '%Y-%m-%d %H:%M:%S'))
        except (ValueError, TypeError):
            pass
    return {'games': sorted(games.items(), key=lambda item: (-item[1]['sessions'], item[0].casefold(), item[0])),
            'sessions': len(sessions), 'seconds': sum(item['seconds'] for item in games.values()),
            'dates': dates, 'invalid_durations': invalid_durations}


def duration_text(seconds):
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f'{hours}h {minutes:02d}m'
    return f'{minutes}m {seconds:02d}s' if minutes else f'{seconds}s'


def build_report_pdf(sessions, filters, logo_path=None, sample=False):
    # Import only when requested so a missing PDF package never breaks startup.
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.colors import HexColor, Color
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError:
        raise RuntimeError('Install PDF support first: python -m pip install reportlab')
    sessions = [dict(session) for session in sessions]
    stats = summarize_sessions(sessions)
    if len(stats['games']) > 20:
        raise ValueError('More than 20 games match. Narrow the game/date filters so every game can fit legibly on one page. No games were omitted.')
    regular, bold = 'Helvetica', 'Helvetica-Bold'
    windows_fonts = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
    if (windows_fonts / 'segoeui.ttf').is_file() and (windows_fonts / 'segoeuib.ttf').is_file():
        if 'HubReport' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('HubReport', str(windows_fonts / 'segoeui.ttf')))
            pdfmetrics.registerFont(TTFont('HubReportBold', str(windows_fonts / 'segoeuib.ttf')))
        regular, bold = 'HubReport', 'HubReportBold'
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(612, 792))
    pdf.setTitle('Carters Lake - Visitor Engagement Report')
    pdf.setAuthor('Carters Lake Game Hub')
    ink, muted, water = HexColor('#193B43'), HexColor('#52696C'), HexColor('#123F50')
    green, teal, pale = HexColor('#2C664E'), HexColor('#218B95'), HexColor('#EAF0ED')
    colors = [teal, green, HexColor('#4779A0'), HexColor('#B18B42'), HexColor('#7F709B'), HexColor('#98A8A2')]

    def text(value, x, y, size=10, color=ink, strong=False, max_width=None, align='left'):
        value = str(value).replace('\n', ' ').replace('\r', ' ')
        font = bold if strong else regular
        if regular == 'Helvetica':
            value = value.encode('cp1252', errors='replace').decode('cp1252')
        if max_width:
            while value and pdfmetrics.stringWidth(value, font, size) > max_width:
                value = value[:-4] + '...' if len(value) > 4 else ''
        pdf.setFillColor(color)
        pdf.setFont(font, size)
        if align == 'right':
            pdf.drawRightString(x, y, value)
        elif align == 'center':
            pdf.drawCentredString(x, y, value)
        else:
            pdf.drawString(x, y, value)

    pdf.setFillColor(water)
    pdf.rect(0, 688, 612, 104, fill=1, stroke=0)
    text('CARTERS LAKE GAME HUB', 36, 762, 10, HexColor('#D0E4DD'), True)
    text('Visitor Engagement Report', 36, 732, 23, HexColor('#FFFFFF'), True)
    text('SAMPLE - FICTIONAL DATA' if sample else 'Ranger analytics / one-page summary', 36, 709, 10, HexColor('#D0E4DD'))
    if logo_path and Path(logo_path).is_file():
        try:
            pdf.drawImage(ImageReader(str(logo_path)), 505, 709, width=70, height=54,
                          preserveAspectRatio=True, anchor='c', mask='auto')
        except Exception:
            pass  # An unavailable logo must not prevent a report.
    generated = datetime.now()
    text('Generated: ' + generated.strftime('%b %d, %Y at %I:%M %p'), 36, 670, 9, muted)
    if stats['dates']:
        coverage = min(stats['dates']).strftime('%b %d, %Y') + ' - ' + max(stats['dates']).strftime('%b %d, %Y')
    else:
        coverage = 'No dated sessions'
    text('Session dates: ' + coverage, 36, 654, 9, muted)
    text('Game: ' + filters.get('game', 'All Games') + ' | Length: ' + filters.get('duration', 'All Durations'),
         36, 638, 9, muted, max_width=540)
    text('Date filters: ' + filters.get('start', 'Any Start Date') + ' to ' + filters.get('end', 'Any End Date'),
         36, 622, 9, muted, max_width=540)
    avg = int(stats['seconds'] / stats['sessions']) if stats['sessions'] else 0
    for x, title, value in [(36, 'TOTAL SESSIONS', str(stats['sessions'])),
                            (220, 'TOTAL PLAY TIME', duration_text(stats['seconds'])),
                            (404, 'AVERAGE SESSION', duration_text(avg))]:
        pdf.setFillColor(pale)
        pdf.roundRect(x, 535, 172, 68, 8, fill=1, stroke=0)
        text(title, x + 12, 581, 8, muted, True)
        text(value, x + 12, 552, 23, green, True, max_width=148)
    counts = category_counts(sessions)
    pdf.setFillColor(pale)
    pdf.roundRect(36, 506, 540, 22, 5, fill=1, stroke=0)
    text('Player categories', 48, 514, 10, ink, True)
    text(f'Child: {counts["child"]:,}', 208, 514, 10)
    text(f'Adult: {counts["adult"]:,}', 326, 514, 10)
    text(f'Not recorded: {counts["unknown"]:,}', 444, 514, 10)
    text('Game usage', 36, 485, 15, ink, True)
    text('Share of recorded sessions', 36, 469, 9, muted)
    chart_games = [(name, item['sessions']) for name, item in stats['games'][:5]]
    remainder = stats['games'][5:]
    if remainder:
        chart_games.append(('Other (' + str(len(remainder)) + ' games)', sum(item['sessions'] for name, item in remainder)))
    cx, cy, radius = 113, 395, 62
    start = 90
    for index, (name, count) in enumerate(chart_games):
        extent = 360 * count / stats['sessions']
        pdf.setFillColor(colors[index])
        pdf.wedge(cx-radius, cy-radius, cx+radius, cy+radius, start, extent, fill=1, stroke=0)
        start += extent
        pdf.setFillColor(colors[index])
        pdf.roundRect(220, 445-index*21, 9, 9, 2, fill=1, stroke=0)
        text(name, 238, 445-index*21, 10, max_width=235)
        text(f'{count} / {count / stats["sessions"]:.0%}', 575, 445-index*21, 10, align='right')
    pdf.setFillColor(HexColor('#FFFFFF'))
    pdf.circle(cx, cy, 41, fill=1, stroke=0)
    text(str(len(stats['games'])), cx, cy+2, 24, green, True, align='center')
    text('games', cx, cy-16, 9, muted, align='center')
    if not stats['sessions']:
        text('No sessions match the selected filters.', 220, 422, 11, muted, max_width=350)
    text('Statistics by game', 36, 318, 15, ink, True)
    pdf.setFillColor(water)
    pdf.roundRect(36, 285, 540, 22, 3, fill=1, stroke=0)
    for value, x, align in [('GAME', 44, 'left'), ('SESSIONS', 354, 'right'), ('PLAY TIME', 463, 'right'), ('AVG. TIME', 566, 'right')]:
        text(value, x, 292, 8, HexColor('#FFFFFF'), True, align=align)
    row_height = min(23, 220 / max(1, len(stats['games'])))
    table_font = 9 if row_height >= 15 else 8
    for index, (name, item) in enumerate(stats['games']):
        bottom = 285 - (index + 1) * row_height
        if index % 2 == 0:
            pdf.setFillColor(pale)
            pdf.rect(36, bottom, 540, row_height, fill=1, stroke=0)
        baseline = bottom + (row_height-table_font)/2 + 2
        text(name, 44, baseline, table_font, max_width=260)
        text(item['sessions'], 354, baseline, table_font, align='right')
        text(duration_text(item['seconds']), 463, baseline, table_font, align='right')
        text(duration_text(item['seconds'] // item['sessions']), 566, baseline, table_font, align='right')
    if not stats['games']:
        text('No play sessions recorded for this selection.', 44, 263, 10, muted)
    notes = 'All matching games appear in the table. The chart groups games after the top five as Other.'
    text(notes, 36, 45, 7.5, muted, max_width=540)
    if stats['invalid_durations']:
        text(f'{stats["invalid_durations"]} invalid duration values counted as zero seconds.', 36, 33, 7.5, muted)
    text('Carters Lake / Ranger Analytics', 36, 18, 8, muted)
    text('1 / 1', 576, 18, 8, muted, align='right')
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def render_report_preview(pdf_bytes):
    """Render the actual PDF in memory; no preview files are saved."""
    try:
        import pypdfium2 as pdfium
        from PIL import Image
    except ImportError:
        raise RuntimeError('Install preview support: python -m pip install pypdfium2 Pillow')
    document = pdfium.PdfDocument(pdf_bytes)
    page = bitmap = None
    try:
        if len(document) != 1:
            raise ValueError('Expected a one-page report.')
        page = document[0]
        bitmap = page.render(scale=1.5)
        image = bitmap.to_pil()
        stream = BytesIO()
        image.save(stream, format='PNG')
        return stream.getvalue()
    finally:
        if bitmap is not None:
            bitmap.close()
        if page is not None:
            page.close()
        document.close()


def save_report_pdf(pdf_bytes, output_directory):
    """Save the previewed PDF with today's date; never overwrite a report."""
    folder = Path(output_directory).expanduser()
    if not folder.is_absolute():
        raise ValueError('Choose an absolute output folder path.')
    if folder.exists() and not folder.is_dir():
        raise ValueError('The output location must be a folder.')
    folder.mkdir(parents=True, exist_ok=True)
    stem = 'Carters-Lake-Report-' + datetime.now().strftime('%Y-%m-%d')
    number = 1
    while True:
        suffix = '' if number == 1 else '-' + str(number)
        target = folder / (stem + suffix + '.pdf')
        try:
            file = target.open('xb')
        except FileExistsError:
            number += 1
            continue
        try:
            with file:
                file.write(pdf_bytes)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return target


def generate_report(sessions, output_directory, filters, logo_path=None, sample=False):
    # Keep compatibility with the previous export API.
    data = build_report_pdf(sessions, filters, logo_path, sample)
    return save_report_pdf(data, output_directory)
