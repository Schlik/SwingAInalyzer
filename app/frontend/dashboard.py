"""NiceGUI layout for the swing analyzer preview."""

from pathlib import Path

from nicegui import ui


DIRECTORY = Path(__file__).parent
INPUT_DIRECTORY = DIRECTORY.parents[1] / 'input'
PROCESSING_OPTIONS = (
    'Extract action segments',
    'Pose landmarks',
    'Swing plane',
    'Track club shaft',
)
# Start and width of each sample clip, as percentages of the timeline.
SAMPLE_SEGMENTS = ((5, 5), (18, 7), (31, 5), (45, 8), (62, 7), (77, 5), (90, 7))
TIME_MARKS = ('0:00', '2:00', '4:00', '6:00', '8:32')


async def show_input_files() -> Path | None:
    try:
        files = sorted(
            (path.name for path in INPUT_DIRECTORY.iterdir() if path.is_file()),
            key=str.casefold,
        )
        message = 'No files found in input.'
    except OSError:
        files = []
        message = 'The input directory is unavailable.'

    with ui.dialog() as dialog, ui.card().classes('w-full max-w-lg'):
        ui.label('Files in input').classes('section-title')
        with ui.column().classes('w-full').style('max-height: 60vh; overflow-y: auto'):
            if files:
                selection = ui.radio(files).classes('w-full break-all')
            else:
                ui.label(message)
        with ui.row().classes('self-end'):
            ui.button('Cancel', on_click=lambda: dialog.submit(None)).props('flat no-caps')
            if files:
                ok = ui.button(
                    'OK', on_click=lambda: dialog.submit(INPUT_DIRECTORY / selection.value)
                )
                ok.disable()
                ok.bind_enabled_from(selection, 'value', backward=bool)
            else:
                ui.button('OK').disable()

    try:
        return await dialog
    finally:
        if not dialog.is_deleted:
            dialog.delete()


def dashboard():
    ui.add_css((DIRECTORY / 'dashboard.css').read_text(encoding='utf-8'))
    ui.colors(primary='#2563eb', positive='#22c55e')

    with ui.element('main').classes('analyzer'):
        with ui.element('header').classes('analyzer-header'):
            ui.icon('videocam', size='20px')
            ui.label('Swing Analyzer').classes('app-title')

        with ui.element('div').classes('workspace'):
            with ui.element('section').classes('video-pane'):
                with ui.element('div').classes('preview-space'):
                    ui.element('div').classes('video-preview')
                with ui.element('div').classes('transport'):
                    for icon, label in (
                        ('skip_previous', 'Previous clip'),
                        ('fast_rewind', 'Rewind'),
                        ('play_circle_outline', 'Play'),
                        ('fast_forward', 'Fast forward'),
                        ('skip_next', 'Next clip'),
                    ):
                        ui.button(icon=icon).props(
                            f'flat round dense color="white" aria-label="{label}" disable'
                        )
                    ui.label('02:14 / 08:32').classes('muted')

            with ui.element('section').classes('processing'):
                ui.label('Video processing').classes('section-title processing-title')
                for index, option in enumerate(PROCESSING_OPTIONS):
                    ui.checkbox(option, value=index == 0).props('dense color=positive')
                ui.label('Motion sensitivity').classes('muted')
                ui.slider(min=0, max=100, value=60).props(
                    'color=blue-grey-5 aria-label="Motion sensitivity"'
                )
                ui.button('Apply processing').props('unelevated no-caps disable').classes('apply')

        with ui.element('section').classes('timeline'):
            ui.label('Video timeline').classes('section-title')
            with ui.element('div').classes('timeline-track'):
                for number, (start, width) in enumerate(SAMPLE_SEGMENTS, start=1):
                    ui.label(str(number)).classes('segment').style(
                        f'left: {start}%; width: {width}%'
                    )
                ui.element('div').classes('playhead')
            with ui.element('div').classes('timeline-times'):
                for time in TIME_MARKS:
                    ui.label(time)
            with ui.element('div').classes('timeline-legend muted'):
                ui.label('Detected action').classes('segment-key')
                ui.label(f'{len(SAMPLE_SEGMENTS)} sample segments')

        with ui.element('footer').classes('analyzer-footer'):
            ui.button(
                'Open Video', on_click=show_input_files
            ).props('outline no-caps color="white"')
            with ui.element('div').classes('exports'):
                ui.button('Export clips').props('outline no-caps color="white" disable')
                ui.button('Export combined video').props('outline no-caps color="white" disable')
