"""NiceGUI layout for the swing analyzer preview."""

import asyncio
import logging
from functools import partial
from mimetypes import guess_type
from pathlib import Path

from nicegui import run, ui

from app.analysis.swing_detector import ANALYSIS_PERCENT, DEFAULT_MODEL, detect_clips


DIRECTORY = Path(__file__).parent
PROJECT_DIRECTORY = DIRECTORY.parents[1]
INPUT_DIRECTORY = PROJECT_DIRECTORY / 'input'
CLIP_DIRECTORY = PROJECT_DIRECTORY / 'output' / 'clips'
LOGGER = logging.getLogger(__name__)


def annotate_spine_clip(source: Path, model: Path) -> Path:
    from app.analysis.pose_tracker import annotate_video

    destination = source.with_name(f'{source.stem}-spine-angle.mp4')
    if not destination.is_file():
        annotate_video(source, destination, model, preserve_audio=True)
    return destination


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
                    'OK',
                    on_click=lambda: dialog.submit(
                        INPUT_DIRECTORY / selection.value if selection.value in files else None
                    ),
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
    recording = None
    selected_clip = None
    has_selected_clip = False
    clip_players = {}
    processing_clips = set()
    overlay_lock = asyncio.Lock()

    def show_player_script(target, *, play=False, emit_selection=False):
        # Start clip playback inside the browser's click handler.
        playback = 'video.play().catch(() => {});' if play else ''
        selection = 'emit();' if emit_selection else ''
        return f"""() => {{
            const video = getHtmlElement({target.id});
            for (const other of video.parentElement.querySelectorAll('video')) {{
                other.hidden = other !== video;
                if (other !== video) other.pause();
            }}
            {playback}
            {selection}
        }}"""

    def update_processing_controls():
        busy = selected_clip in processing_clips
        apply_button.set_enabled(selected_clip is not None and spine_angle.value and not busy)
        overlay_status.set_visibility(busy)

    def select_original():
        nonlocal selected_clip
        selected_clip = None
        update_processing_controls()

    async def apply_processing():
        source = selected_clip
        if source is None or not spine_angle.value or source in processing_clips:
            return
        clip_player = clip_players[source]
        processing_clips.add(source)
        update_processing_controls()
        try:
            async with overlay_lock:
                if selected_clip != source or not spine_angle.value:
                    return
                annotated = await run.io_bound(annotate_spine_clip, source, PROJECT_DIRECTORY / DEFAULT_MODEL)
            if annotated is not None and selected_clip == source and spine_angle.value and not clip_player.is_deleted:
                clip_player.set_source(annotated)
        except Exception:
            LOGGER.exception('Spine angle processing failed')
            if selected_clip == source:
                ui.notify('Could not draw the spine angle for this clip.', type='negative')
        finally:
            processing_clips.discard(source)
            update_processing_controls()

    async def select_clip(source: Path):
        nonlocal selected_clip, has_selected_clip
        if source not in clip_players:
            return
        auto_process = has_selected_clip and selected_clip != source and spine_angle.value
        selected_clip = source
        has_selected_clip = True
        if not spine_angle.value:
            clip_players[source].set_source(source)
        update_processing_controls()
        if auto_process:
            await apply_processing()

    def change_spine_angle():
        if not spine_angle.value and selected_clip is not None:
            clip_players[selected_clip].set_source(selected_clip)
        update_processing_controls()

    async def open_video():
        nonlocal recording, has_selected_clip
        source = await show_input_files()
        if source is None:
            return
        media_type, _ = guess_type(source.name)
        if not source.is_file() or not (media_type or '').startswith('video/'):
            ui.notify('Select an available video file.', type='warning')
            return
        select_original()
        if recording != source:
            recording = source
            has_selected_clip = False
            clip_list.clear()
            for clip_player in clip_players.values():
                clip_player.delete()
            clip_players.clear()
            clip_list.set_visibility(False)
            processing.set_visibility(False)
            detection_status.set_visibility(False)
            detect_swings.disable()
            detect_swings.set_visibility(True)
        player.set_source(source)
        player.set_visibility(True)
        transport.set_visibility(False)
        ui.run_javascript(f'({show_player_script(player)})()')

    async def process_swings():
        if recording is None or not detect_swings.enabled:
            return
        source = recording
        detect_swings.disable()
        detect_swings.set_visibility(False)
        open_button.disable()
        loop = asyncio.get_running_loop()

        def update_progress(percent: int):
            if progress_bar.is_deleted:
                return
            phase = 'Detecting swings' if percent < ANALYSIS_PERCENT else 'Exporting clips'
            detection_status.set_text(f'{phase}… {percent}%')
            progress_bar.set_value(percent / 100)

        update_progress(0)
        detection_status.set_visibility(True)
        progress_bar.set_visibility(True)
        try:
            clips = await run.io_bound(
                detect_clips, source, CLIP_DIRECTORY, PROJECT_DIRECTORY / DEFAULT_MODEL,
                on_progress=lambda percent: loop.call_soon_threadsafe(update_progress, percent),
            )
        except Exception as error:
            LOGGER.exception('Swing detection failed')
            detection_status.set_text(f'Swing detection failed: {error}')
            detect_swings.set_visibility(True)
            detect_swings.enable()
            return
        finally:
            progress_bar.set_visibility(False)
            open_button.enable()

        if not clips:
            detection_status.set_text('No swings detected.')
            return
        detection_status.set_visibility(False)
        clip_list.set_visibility(True)
        with clip_list:
            ui.button('Original video').props('outline no-caps').on(
                'click', select_original, js_handler=show_player_script(player, emit_selection=True)
            )
            for index, clip in enumerate(clips, start=1):
                with video_preview:
                    clip_player = ui.video(clip.path).classes('video-player').props('hidden preload=none')
                    clip_player.on('loadeddata', js_handler="""(event) => {
                        const video = event.target;
                        if (!video.hidden) video.play().catch(() => {});
                    }""")
                    clip_players[clip.path] = clip_player
                ui.button(
                    f'Swing {index} · {clip.start:.1f}–{clip.end:.1f} s',
                ).props('unelevated no-caps').on(
                    'click', partial(select_clip, clip.path),
                    js_handler=show_player_script(clip_player, play=True, emit_selection=True),
                )
        processing.set_visibility(True)

    with ui.element('main').classes('analyzer'):
        with ui.element('header').classes('analyzer-header'):
            ui.icon('videocam', size='20px')
            ui.label('Swing Analyzer').classes('app-title')

        with ui.element('div').classes('workspace'):
            with ui.element('section').classes('swing-clips'):
                ui.label('Swing Detected Clips').classes('section-title')
                detect_swings = ui.button('Detect Swings in Video', on_click=process_swings).props(
                    'unelevated no-caps'
                ).classes('detect-swings')
                detect_swings.disable()
                detection_status = ui.label().classes('muted')
                detection_status.set_visibility(False)
                progress_bar = ui.linear_progress(show_value=False, size='8px').classes('w-full').props('rounded')
                progress_bar.set_visibility(False)
                clip_list = ui.column().classes('clip-list')
                clip_list.set_visibility(False)

            with ui.element('section').classes('video-pane'):
                with ui.element('div').classes('preview-space'):
                    with ui.element('div').classes('video-frame'):
                        with ui.element('div').classes('video-preview') as video_preview:
                            player = ui.video('').classes('video-player')
                            player.set_visibility(False)
                        with ui.element('div').classes('transport') as transport:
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

        with ui.element('section').classes('processing') as processing:
            ui.label('Video processing').classes('section-title')
            with ui.element('div').classes('processing-controls'):
                spine_angle = ui.checkbox(
                    'Draw Spine Angle', on_change=change_spine_angle
                ).props('dense color=positive')
                apply_button = ui.button('Apply processing', on_click=apply_processing).props(
                    'unelevated no-caps'
                ).classes('apply')
                apply_button.disable()
                overlay_status = ui.label('Drawing spine angle…').classes('muted')
                overlay_status.set_visibility(False)
        processing.set_visibility(False)

        with ui.element('footer').classes('analyzer-footer'):
            open_button = ui.button(
                'Open Video', on_click=open_video
            ).props('outline no-caps color="white"')
            with ui.element('div').classes('exports'):
                ui.button('Export clips').props('outline no-caps color="white" disable')
                ui.button('Export combined video').props('outline no-caps color="white" disable')

    def handle_video_error():
        detect_swings.disable()
        ui.notify(
            'The video could not be played. Check that its codec is supported.',
            type='warning',
        )

    def handle_video_loaded():
        if detect_swings.visible and player.source == recording:
            detect_swings.enable()

    player.on('loadeddata', handle_video_loaded, args=[])
    player.on('error', handle_video_error, args=[])
