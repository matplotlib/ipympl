"""Tests for displaying multiple figures via plt.show() and %run."""

from unittest.mock import patch

import matplotlib
import matplotlib.pyplot as plt
import pytest
from IPython.core.interactiveshell import InteractiveShell

import ipympl.backend_nbagg as backend_nbagg
from ipympl.backend_nbagg import _Backend_ipympl, flush_figures


@pytest.fixture
def ipympl_env():
    """Set up ipympl backend and restore figure and interactive state."""
    was_interactive = plt.isinteractive()
    matplotlib.use('module://ipympl.backend_nbagg')
    plt.close('all')
    _Backend_ipympl._to_show.clear()
    _Backend_ipympl._draw_called = False
    try:
        yield
    finally:
        plt.close('all')
        _Backend_ipympl._to_show.clear()
        _Backend_ipympl._draw_called = False
        if was_interactive:
            plt.ion()
        else:
            plt.ioff()


class _DummyShell(InteractiveShell):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.events.register('post_execute', flush_figures)

    def enable_gui(self, gui=None):
        pass


def test_show_displays_all_figures_noninteractive(ipympl_env):
    """plt.show() displays every figure created while interactive mode is off."""
    plt.ioff()
    fig1 = plt.figure()
    plt.plot([1, 2], [1, 2])
    fig2 = plt.figure()
    plt.plot([1, 2], [2, 1])

    displayed = []
    with patch.object(
        backend_nbagg, 'display', side_effect=lambda obj, **kw: displayed.append(obj)
    ):
        plt.show()
        plt.show()

    assert displayed == [fig1.canvas, fig2.canvas]


def test_run_magic_displays_all_figures(ipympl_env, tmp_path):
    """%run displays all figures created in the executed script."""
    script = tmp_path / 'plot_script.py'
    script.write_text(
        'import matplotlib.pyplot as plt\n'
        'plt.figure(); plt.plot([1, 2], [1, 2])\n'
        'plt.figure(); plt.plot([1, 2], [2, 1])\n'
    )

    shell = _DummyShell()
    displayed = []
    with patch.object(
        backend_nbagg, 'display', side_effect=lambda obj, **kw: displayed.append(obj)
    ):
        shell.run_line_magic('matplotlib', 'ipympl')
        shell.run_cell(f'%run {script}')

    assert [canvas.figure.number for canvas in displayed] == [1, 2]


def test_run_magic_does_not_redisplay_previously_flushed_figure(ipympl_env, tmp_path):
    """%run does not re-display figures already displayed in earlier cells."""
    script = tmp_path / 'plot_script.py'
    script.write_text(
        'import matplotlib.pyplot as plt\n'
        'plt.figure(); plt.plot([1, 2], [3, 4])\n'
        'plt.figure(); plt.plot([1, 2], [5, 6])\n'
    )

    shell = _DummyShell()
    displayed = []
    with patch.object(
        backend_nbagg, 'display', side_effect=lambda obj, **kw: displayed.append(obj)
    ):
        shell.run_line_magic('matplotlib', 'ipympl')
        shell.run_cell(
            'import matplotlib.pyplot as plt\nplt.figure(); plt.plot([1, 2])'
        )
        assert [canvas.figure.number for canvas in displayed] == [1]

        displayed.clear()
        shell.run_cell(f'%run {script}')

    assert [canvas.figure.number for canvas in displayed] == [2, 3]


def test_show_interactive_does_not_duplicate_on_flush_or_repeat(ipympl_env):
    """plt.show() in interactive mode displays each pending figure once."""
    plt.ion()
    fig1 = plt.figure()
    plt.plot([1, 2], [1, 2])
    fig2 = plt.figure()
    plt.plot([1, 2], [2, 1])

    displayed = []
    with patch.object(
        backend_nbagg, 'display', side_effect=lambda obj, **kw: displayed.append(obj)
    ):
        plt.show()
        flush_figures()
        plt.show()

    assert displayed == [fig1.canvas, fig2.canvas]


def test_closing_message_allows_redisplay_on_show(ipympl_env):
    """A figure whose widget was closed on the frontend is displayed again on show()."""
    plt.ion()
    fig1 = plt.figure()
    plt.plot([1, 2], [1, 2])

    displayed = []
    with patch.object(
        backend_nbagg, 'display', side_effect=lambda obj, **kw: displayed.append(obj)
    ):
        flush_figures()
        assert displayed == [fig1.canvas]

        fig1.canvas._handle_message(None, {'type': 'closing'}, [])
        plt.show()

    assert displayed == [fig1.canvas, fig1.canvas]
