"""
Argus CAD CAM - View, Edit and Help menu order.

Rearranges the View menu (with a View > Advanced submenu) and the Edit menu,
and reduces the Help menu to "What's This?" (more entries will be added later).
The app rebuilds its menus on every workbench switch, so the order is applied
again after each switch and whenever a menu is opened. Commands not listed here
keep their place after the item they followed, so other workbenches' additions
are not lost (e.g. Part Design's own Duplicate command in Edit).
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
    "@SUBMENU",
]
_ARGUS_VIEW_ADVANCED = [
    "Std_FreezeViews", "&Stereo", "Std_TextureMapping", "Std_ViewVR",
    "Std_ToggleNavigation", _ARGUS_SEP,
    "Std_LinkSelectActions", "Std_TreeViewActions",
]

_ARGUS_EDIT_ORDER = [
    "Std_Undo", "Std_Redo", _ARGUS_SEP,
    "Std_Cut", "Std_Copy", "Std_Paste", "Std_DuplicateSelection", "Std_Delete", _ARGUS_SEP,
    "Std_SelectAll", "Std_BoxSelection", "Std_BoxElementSelection", _ARGUS_SEP,
    "Std_Placement", "Std_TransformManip", "Std_Alignment", _ARGUS_SEP,
    "Std_Properties", "Std_Edit", "Std_UserEditMode", _ARGUS_SEP,
    "Std_Refresh", "Std_SendToPythonConsole", _ARGUS_SEP,
    "Std_DlgPreferences",
]

# Help keeps only these commands; everything else is removed from the menu.
_ARGUS_HELP_ORDER = [
    "Std_WhatsThis",
]

# menu name -> (order, submenu title, submenu order, a command that must be present,
#               drop commands that are not listed)
_ARGUS_MENUS = {
    "&View": (_ARGUS_VIEW_ORDER, "&Advanced", _ARGUS_VIEW_ADVANCED, "Std_RandomColor", False),
    "&Edit": (_ARGUS_EDIT_ORDER, None, [], "Std_Undo", False),
    "&Help": (_ARGUS_HELP_ORDER, None, [], "Std_WhatsThis", True),
}


def _argus_key(action):
    data = action.data()
    return data if isinstance(data, str) else ""


def _argus_arrange_menu(menu, order, sub_title, sub_order, required, drop_others=False):
    if menu is None or menu.property("argusArranged"):
        return
    actions = list(menu.actions())
    if not any(_argus_key(a) == required for a in actions):
        return  # not the menu we know; leave it alone

    # Group actions by command; unknown ones follow the item they came after.
    groups = {}
    extras = {}
    known = set(order) | set(sub_order)
    prev = None
    for a in actions:
        key = _argus_key(a)
        if a.isSeparator() or key == "Separator":
            continue
        if key in known:
            groups.setdefault(key, []).append(a)
            prev = key
        elif not drop_others:
            extras.setdefault(prev, []).append(a)

    for a in actions:
        menu.removeAction(a)

    def build_submenu(parent):
        sub = QtGui.QMenu(QtGui.QApplication.translate("Workbench", sub_title), parent)
        sub.setObjectName(sub_title)
        sub.menuAction().setData(sub_title)
        add_list(sub, sub_order)
        return sub.menuAction() if sub.actions() else None

    def add_list(target, keys):
        pending_sep = False
        added = False
        for key in keys:
            if key == _ARGUS_SEP:
                pending_sep = added
                continue
            if key == "@SUBMENU":
                sub = build_submenu(target) if sub_title else None
                items = [sub] if sub is not None else []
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

    # Items that came before anything known go first.
    for a in extras.get(None, []):
        menu.addAction(a)
    add_list(menu, order)
    menu.setProperty("argusArranged", True)


# Python wrappers of the main window, menu bar and menu actions are kept for the
# whole session: if they were garbage-collected, PySide would invalidate the
# wrappers of their child menus while we are still using them.
_argus_keep = {}


def _argus_menu_bar():
    if "mb" not in _argus_keep:
        mw = FreeCADGui.getMainWindow()
        if not mw:
            return None
        _argus_keep["mw"] = mw
        _argus_keep["mb"] = mw.menuBar()
    return _argus_keep["mb"]


def argus_apply_menus(*_args):
    try:
        mb = _argus_menu_bar()
        if mb is None:
            return
        for a in mb.actions():
            name = _argus_key(a)
            if name not in _ARGUS_MENUS or a.menu() is None:
                continue
            _argus_keep["action " + name] = a
            menu = a.menu()
            if not menu.property("argusHooked"):
                menu.setProperty("argusHooked", True)
                # Re-find the menus when one opens instead of holding on to this wrapper.
                menu.aboutToShow.connect(argus_apply_menus)
            _argus_arrange_menu(menu, *_ARGUS_MENUS[name])
    except Exception as e:
        FreeCAD.Console.PrintWarning("Argus: menu order not applied: {}\n".format(e))


# Kept under its old name for anything that already calls it.
argus_apply_view_menu = argus_apply_menus


def _argus_on_workbench(*_args):
    # Menus are rebuilt during the switch; rearrange once it has finished.
    QtCore.QTimer.singleShot(0, argus_apply_menus)


def _argus_hook_workbench_switch():
    try:
        _argus_menu_bar()
        mw = _argus_keep.get("mw")
        if mw is not None and not mw.property("argusViewMenuHooked"):
            mw.setProperty("argusViewMenuHooked", True)
            mw.workbenchActivated.connect(_argus_on_workbench)
    except Exception as e:
        FreeCAD.Console.PrintWarning("Argus: menu hook failed: {}\n".format(e))
    argus_apply_menus()


def install():
    """Hook the menu reorder into the main window (call once at GUI start)."""
    QtCore.QTimer.singleShot(0, _argus_hook_workbench_switch)
    QtCore.QTimer.singleShot(1000, argus_apply_menus)
