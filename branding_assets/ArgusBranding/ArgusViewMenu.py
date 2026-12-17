"""
Argus CAD CAM - View menu order.

Rearranges the View menu and adds a View > Advanced submenu. The app rebuilds its
menus on every workbench switch, so the order is applied again after each switch
and whenever the menu is opened. Commands not listed here keep their place after
the item they followed, so other workbenches' additions are not lost.
"""

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

_ARGUS_SEP = "---"
_ARGUS_VIEW_ORDER = [
    "Standard &Views", "&Zoom", "Std_MainFullscreen", _ARGUS_SEP,
    "Std_DrawStyle", "Std_OrthographicCamera", "Std_PerspectiveCamera",
    "Std_ToggleTransparency", "Std_SelBoundingBox", "Std_ToggleClipPlane", _ARGUS_SEP,
    "V&isibility", "Std_AxisCross", _ARGUS_SEP,
    "Std_RandomColor", "Std_SetMaterial", "Std_SetAppearance", "Part_ColorPerFace", _ARGUS_SEP,
    "Std_ViewCreate", "Std_ViewDockUndockFullscreen", "Std_DockViewMenu",
    "Std_ToolBarMenu", "Std_Workbench", "Std_DockOverlay", "Std_ToggleBottomPanels",
    "Std_ViewStatusBar", _ARGUS_SEP,
    "&Advanced",  # already built in (compiled Argus builds): keep it as is
    "@ADVANCED",
]
_ARGUS_ADVANCED = [
    "Std_FreezeViews", "&Stereo", "Std_TextureMapping", "Std_ViewVR",
    "Std_ToggleNavigation", _ARGUS_SEP,
    "Std_LinkSelectActions", "Std_TreeViewActions",
]

def _argus_key(action):
    data = action.data()
    return data if isinstance(data, str) else ""

def _argus_arrange_view_menu(menu):
    if menu is None or menu.property("argusArranged"):
        return
    actions = list(menu.actions())
    if not any(_argus_key(a) == "Std_RandomColor" for a in actions):
        return  # not the View menu we know; leave it alone

    # Group actions by command; unknown ones follow the item they came after.
    groups = {}
    extras = {}
    known = set(_ARGUS_VIEW_ORDER) | set(_ARGUS_ADVANCED)
    prev = None
    for a in actions:
        key = _argus_key(a)
        if a.isSeparator() or key == "Separator":
            continue
        if key in known:
            groups.setdefault(key, []).append(a)
            prev = key
        else:
            extras.setdefault(prev, []).append(a)

    for a in actions:
        menu.removeAction(a)

    def add_list(target, order):
        pending_sep = False
        added = False
        for key in order:
            if key == _ARGUS_SEP:
                pending_sep = added
                continue
            if key == "@ADVANCED":
                items = [_argus_build_advanced(target, groups, extras)]
                items = [i for i in items if i is not None]
            else:
                items = groups.get(key, []) + extras.get(key, [])
            if not items:
                continue
            if pending_sep:
                target.addSeparator()
                pending_sep = False
            for a in items:
                target.addAction(a)
            added = True

    def _argus_build_advanced(parent, groups, extras):
        sub = QtGui.QMenu(QtGui.QApplication.translate("Workbench", "&Advanced"), parent)
        sub.setObjectName("&Advanced")
        sub.menuAction().setData("&Advanced")
        add_list(sub, _ARGUS_ADVANCED)
        return sub.menuAction() if sub.actions() else None

    # Items that came before anything known (prev=None) go first.
    for a in extras.get(None, []):
        menu.addAction(a)
    add_list(menu, _ARGUS_VIEW_ORDER)
    menu.setProperty("argusArranged", True)

# Python wrappers of the main window and menu bar are kept for the whole session:
# if they were garbage-collected, PySide would invalidate the wrappers of their
# child menus while we are still using them.
_argus_keep = {}

def _argus_find_view_menu():
    mw = _argus_keep.get("mw")
    if mw is None:
        mw = FreeCADGui.getMainWindow()
        if not mw:
            return None
        _argus_keep["mw"] = mw
        _argus_keep["mb"] = mw.menuBar()
    for a in _argus_keep["mb"].actions():
        if _argus_key(a) == "&View" and a.menu() is not None:
            # Keep the menu's action wrapper too: dropping it invalidates the menu wrapper.
            _argus_keep["view_action"] = a
            return a.menu()
    return None

def argus_apply_view_menu(*_args):
    try:
        menu = _argus_find_view_menu()
        if menu is None:
            return
        if not menu.property("argusHooked"):
            menu.setProperty("argusHooked", True)
            # Re-find the menu when it opens instead of holding on to this wrapper.
            menu.aboutToShow.connect(argus_apply_view_menu)
        _argus_arrange_view_menu(menu)
    except Exception as e:
        FreeCAD.Console.PrintWarning("Argus: View menu order not applied: {}\n".format(e))

def _argus_on_workbench(*_args):
    # Menus are rebuilt during the switch; rearrange once it has finished.
    QtCore.QTimer.singleShot(0, argus_apply_view_menu)

def _argus_hook_workbench_switch():
    try:
        _argus_find_view_menu()
        mw = _argus_keep.get("mw")
        if mw is not None and not mw.property("argusViewMenuHooked"):
            mw.setProperty("argusViewMenuHooked", True)
            mw.workbenchActivated.connect(_argus_on_workbench)
    except Exception as e:
        FreeCAD.Console.PrintWarning("Argus: View menu hook failed: {}\n".format(e))
    argus_apply_view_menu()

def install():
    """Hook the View menu reorder into the main window (call once at GUI start)."""
    QtCore.QTimer.singleShot(0, _argus_hook_workbench_switch)
    QtCore.QTimer.singleShot(1000, argus_apply_view_menu)
