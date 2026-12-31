"""Luna Hands integration: validated plans on a synthetic 800x600 desktop.
No screenshot capture, real input injection, shell launch or remote provider.
"""
import sys, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from luna_hands import (
    ActionGuard,
    ActionRunner,
    CanvasSnapshot,
    MonotonicClock,
    ParsedAction,
    ScreenBounds,
    create_sink,
    parse_script,
    quote_arg,
)

WIDTH, HEIGHT = 800, 600
ALLOWED = {'move', 'click', 'type', 'say', 'done'}


async def preview(lines, goal='Review a simulated editor draft'):
    if not isinstance(lines, str) or len(lines) > 2000:
        raise ValueError('Plan too long')
    raw = [x for x in lines.strip().splitlines() if x.strip()]
    if not raw or len(raw) > 12:
        raise ValueError('Use 1–12 lines')
    commands = parse_script(lines, width=WIDTH, height=HEIGHT)
    if len(commands) != len(raw):
        raise ValueError('Every line must be an action')
    snapshot = CanvasSnapshot(b'', WIDTH, HEIGHT, 0, bounds=ScreenBounds(0, 0, WIDTH, HEIGHT, 1.0))
    sink = create_sink(False)
    runner = ActionRunner(sink, MonotonicClock(), live=False)
    guard = ActionGuard(live=False, platform='windows')
    rows = []
    draft = ''
    focused = False
    for c in commands:
        if not isinstance(c, ParsedAction):
            rows.append({'line': c.raw, 'status': 'rejected', 'detail': c.reason})
            continue
        # Keep output reviewable; refuse arbitrary commands or hidden key chords.
        if c.verb not in ALLOWED:
            rows.append({'line': c.raw, 'status': 'blocked', 'detail': 'Outside the sandbox allowlist'})
            continue
        if c.verb == 'click' and (c.params.get('button', 'left') != 'left' or c.params.get('count', 1) != 1):
            rows.append({'line': c.raw, 'status': 'blocked', 'detail': 'Only a single left click is permitted'})
            continue
        verdict = await guard.evaluate(
            c,
            snapshot,
            goal=goal,
            target_desc='text area "Synthetic editor"' if c.verb == 'type' and focused else '',
            target_elements=[{'role': 'AXTextArea', 'title': 'Synthetic editor'}] if c.verb == 'type' and focused else [],
        )
        if not verdict.allowed:
            rows.append({'line': c.raw, 'status': 'blocked', 'detail': verdict.reason or verdict.verdict})
            continue
        if c.verb == 'click':
            focused = 40 <= c.params['x'] <= 760 and 110 <= c.params['y'] <= 500
        if c.verb == 'type':
            if not focused or any(ord(ch) < 32 for ch in c.params['text']) or len(c.params['text']) > 500:
                rows.append({'line': c.raw, 'status': 'blocked', 'detail': 'Focus the simulated editor first; plain text only'})
                continue
        r = await runner.run_step(c, snapshot)
        if r.injected:
            raise RuntimeError('Simulation must not post OS input')
        if r.error:
            rows.append({'line': c.raw, 'status': 'rejected', 'detail': r.error})
            continue
        if c.verb == 'type':
            draft += c.params['text']
        rows.append({'line': c.raw, 'status': 'simulated', 'detail': f'{len(r.events)} mapped event(s)'})
    runner.release_all()
    return {'mode': 'Luna Hands dry-run', 'rows': rows, 'draft': draft, 'events': len(sink.recorded), 'injected': False}


def run_preview(lines, goal='Review a simulated editor draft'):
    return asyncio.run(preview(lines, goal))


def plan(goal, infer):
    import json
    if not isinstance(goal, str) or not 1 <= len(goal.strip()) <= 500:
        raise ValueError()
    # Fixed target geometry is trusted application data, not model output.
    # The model supplies only the text; the adapter generates Luna Hands commands.
    result = infer(
        'Draft task: ' + goal + '\nReturn only JSON with exactly one string field named "draft". Example: {"draft":"My short note"}. The draft must be one line, no more than 500 characters. No Markdown, no external actions.',
        'You are Luna. Generate the requested plain-text draft for a synthetic editor. Do not invent execution.',
    )
    result = result.strip()
    if result.startswith('```') and result.endswith('```'):
        result = result.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    data = json.loads(result)
    if not isinstance(data, dict) or set(data) != {'draft'} or not isinstance(data['draft'], str):
        raise ValueError('Invalid planner response')
    draft = data['draft']
    if not 1 <= len(draft) <= 500 or any(ord(c) < 32 for c in draft):
        raise ValueError('Invalid draft')
    commands = 'click 100 150\ntype ' + quote_arg(draft) + '\ndone "Draft ready"'
    return {'commands': commands, 'preview': run_preview(commands, goal)}


def native_editor(text, ocr=False):
    """Replay a reviewed plain-text draft into a private Win32 EDIT control.
    No global pointer/keyboard injection; never target a user window.
    This is a native automation proof, not desktop-wide control.
    """
    import ctypes
    from ctypes import wintypes
    if not isinstance(text, str) or not 1 <= len(text) <= 500 or any(ord(c) < 32 for c in text):
        raise ValueError('Plain text, 1–500 characters only')
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    user.CreateWindowExW.restype = wintypes.HWND
    user.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user.SendMessageW.restype = ctypes.c_ssize_t
    user.DestroyWindow.argtypes = [wintypes.HWND]
    user.DestroyWindow.restype = wintypes.BOOL
    user.IsWindow.argtypes = [wintypes.HWND]
    user.IsWindow.restype = wintypes.BOOL
    hwnd = user.CreateWindowExW(0, 'EDIT', '', 0x80000000 | 0x0080, 0, 0, 400, 150, None, None, None, None)
    if not hwnd:
        raise OSError(ctypes.get_last_error(), 'Could not create private Windows editor')
    import perception, mind
    initial = perception.rendering(hwnd)

    class EditorOnly:
        max_type_chars = 500
        is_live = True

        def post(self, event):
            mind.gate()
            if event.kind != 'unicode' or not user.IsWindow(hwnd):
                raise PermissionError('Only text in the owned test editor is allowed')
            b = (event.text or '').encode('utf-16-le')
            for i in range(0, len(b), 2):
                user.SendMessageW(hwnd, 0x0102, int.from_bytes(b[i:i + 2], 'little'), 1)

    async def execute():
        c = parse_script('type ' + quote_arg(text))[0]
        assert isinstance(c, ParsedAction) and c.verb == 'type'
        guard = ActionGuard(live=True, platform='windows')
        verdict = await guard.evaluate(
            c,
            goal='Write a private scratch note',
            target_desc='text area "Private scratch editor"',
            target_elements=[{'role': 'AXTextArea', 'title': 'Private scratch editor'}],
        )
        if not verdict.allowed:
            raise PermissionError('Luna Hands guard refused the text')
        runner = ActionRunner(EditorOnly(), MonotonicClock(), live=True)
        result = await runner.run_step(c, None)
        if result.error:
            raise RuntimeError(result.error)
        n = user.SendMessageW(hwnd, 0x000E, 0, 0)
        buffer = ctypes.create_unicode_buffer(n + 1)
        user.SendMessageW(hwnd, 0x000D, n + 1, ctypes.addressof(buffer))
        actual = buffer.value
        if actual != text:
            raise RuntimeError('Native editor result mismatch')
        changed = perception.rendering(hwnd) != initial
        mind.event('ok' if changed else 'warning', 'native_editor', 'Rendered pixels changed' if changed else 'No visual delta detected. Text verified only.')
        ocr_status = 'off'
        if ocr:
            mind.gate()
            try:
                recognized = perception.rendering(hwnd, True)
                ocr_status = 'matched' if recognized.strip() == actual.strip() else 'mismatch'
            except Exception:
                ocr_status = 'unavailable'
            mind.event('ok' if ocr_status == 'matched' else 'warning', 'ocr', 'Private editor OCR ' + ocr_status)
        return dict(ocr=ocr_status, visualChange=changed, mode='Luna Hands private native editor', text=actual, events=len(result.events), globalInput=False)

    try:
        return asyncio.run(execute())
    finally:
        user.DestroyWindow(hwnd)
