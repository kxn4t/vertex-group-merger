from contextlib import contextmanager

import bpy
from bpy.app.handlers import persistent
from bpy.props import (
    BoolProperty,
    IntProperty,
    StringProperty,
    CollectionProperty,
    PointerProperty,
    EnumProperty,
)
from bpy.types import Operator, Panel, PropertyGroup, UIList, Object, VertexGroup
from typing import List, Dict, Set, Optional, Any
from .translations import translations_dict

# Anchor for Shift+Click range selection (index into source_groups, -1 = none)
_range_selection_state = {
    "last_clicked_index": -1,
}


@persistent
def reset_range_anchor(*_args) -> None:
    """Forget the anchor when undo/redo/file load changes the checks behind it"""
    _range_selection_state["last_clicked_index"] = -1


_anchor_reset_handlers = (
    bpy.app.handlers.undo_post,
    bpy.app.handlers.redo_post,
    bpy.app.handlers.load_post,
)

# Tracking for UI updates
_last_object_id = None
_last_target_group = ""
_last_vg_names = ()


class MESH_OT_merge_vertex_groups(Operator):
    """Merge selected vertex groups into specified target group"""

    bl_idname = "mesh.merge_vertex_groups"
    bl_label = "Merge Vertex Groups"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context) -> bool:
        obj = context.active_object
        if not (
            obj
            and obj.type == "MESH"
            and obj.mode != "EDIT"
            and len(obj.vertex_groups) > 1
        ):
            return False

        # The checks belong to the list the user last saw; never apply them to
        # another object (or to renamed groups) whose list was not rebuilt yet
        if not source_list_is_current(context):
            cls.poll_message_set(
                bpy.app.translations.pgettext_tip(
                    "The source group list is out of date. Open the Vertex Group Merger panel in the sidebar to refresh it"
                )
            )
            return False

        return True

    def execute(self, context) -> Set[str]:
        obj: Object = context.active_object
        settings = context.scene.vertex_group_merger

        # Get target group
        target_group_name: str = settings.target_group
        target_group: Optional[VertexGroup] = obj.vertex_groups.get(target_group_name)

        if not target_group:
            self.report(
                {"ERROR"}, bpy.app.translations.pgettext("Target group not found")
            )
            return {"CANCELLED"}

        # Get source groups (re-resolve, exclude missing groups and target)
        source_groups: List[VertexGroup] = [
            g
            for name in (item.name for item in settings.source_groups if item.use)
            if (g := obj.vertex_groups.get(name)) is not None
            and name != target_group_name
        ]

        if not source_groups:
            self.report(
                {"ERROR"}, bpy.app.translations.pgettext("No source groups selected")
            )
            return {"CANCELLED"}

        # Perform merge operation
        self.merge_vertex_groups(
            obj,
            source_groups,
            target_group,
            settings.maintain_total_weight,
            settings.keep_source_groups,
            settings.operation_mode,
        )

        # Update list
        update_source_groups(self, context)

        # Set target group as active to show merge result immediately
        target_group_index = -1
        for i, vg in enumerate(obj.vertex_groups):
            if vg.name == target_group_name:
                target_group_index = i
                break

        if target_group_index >= 0:
            obj.vertex_groups.active_index = target_group_index

        return {"FINISHED"}

    def merge_vertex_groups(
        self,
        obj: Object,
        source_groups: List[VertexGroup],
        target_group: VertexGroup,
        maintain_total_weight: bool,
        keep_source_groups: bool,
        operation_mode: str,
    ) -> None:
        """
        Merge source vertex groups into target group

        Args:
            obj: Object containing vertex groups
            source_groups: List of source vertex groups to merge
            target_group: Target vertex group to merge into
            maintain_total_weight: Flag to keep total weight ≤ 1.0
            keep_source_groups: Flag to keep source groups after merging
            operation_mode: 'ADD' or 'SUBTRACT' operation mode
        """
        # Calculate merged weights in a single pass using vertex.groups
        vertex_weights: Dict[int, float] = self._calculate_vertex_weights(
            obj, source_groups, target_group, maintain_total_weight, operation_mode
        )

        # Apply new weights to target group
        removed_vertices = self._apply_weights_to_target(target_group, vertex_weights)

        # Save source group names before deletion
        source_names: List[str] = [group.name for group in source_groups]

        # Remove source groups (only if keep_source_groups is False)
        if not keep_source_groups:
            for group in reversed(source_groups):
                obj.vertex_groups.remove(group)

        # Report success with operation-specific message
        source_list = ", ".join(source_names)
        if operation_mode == "ADD":
            # Use complete translatable message with placeholders
            success_message = bpy.app.translations.pgettext(
                "Groups {source} merged into {target}"
            ).format(source=source_list, target=target_group.name)
        else:  # SUBTRACT
            success_message = bpy.app.translations.pgettext(
                "Groups {source} subtracted from {target}"
            ).format(source=source_list, target=target_group.name)
            if removed_vertices > 0:
                vertices_msg = bpy.app.translations.pgettext(
                    "{count} vertices removed with zero weight"
                ).format(count=removed_vertices)
                success_message += f" ({vertices_msg})"

        if keep_source_groups:
            success_message += (
                f" {bpy.app.translations.pgettext('(source groups kept)')}"
            )

        self.report({"INFO"}, success_message)

    def _calculate_vertex_weights(
        self,
        obj: Object,
        source_groups: List[VertexGroup],
        target_group: VertexGroup,
        maintain_total_weight: bool,
        operation_mode: str,
    ) -> Dict[int, float]:
        """Collect relevant vertices and calculate merged weights in a single pass"""
        target_idx: int = target_group.index
        source_indices: Set[int] = {g.index for g in source_groups}
        vertex_weights: Dict[int, float] = {}

        for v in obj.data.vertices:
            target_weight: float = 0.0
            source_sum: float = 0.0
            relevant: bool = False

            for g in v.groups:
                if g.group == target_idx:
                    target_weight = g.weight
                    relevant = True
                elif g.group in source_indices:
                    source_sum += g.weight
                    relevant = True

            if not relevant:
                continue

            if operation_mode == "ADD":
                weight = target_weight + source_sum
            else:  # SUBTRACT
                weight = target_weight - source_sum

            weight = max(0.0, weight)
            if operation_mode == "SUBTRACT" and weight < 1e-6:
                weight = 0.0
            if maintain_total_weight and weight > 1.0:
                weight = 1.0

            vertex_weights[v.index] = weight

        return vertex_weights

    def _apply_weights_to_target(
        self,
        target_group: VertexGroup,
        vertex_weights: Dict[int, float],
    ) -> int:
        """
        Apply calculated weights to target group and remove zero-weight vertices

        Args:
            target_group: Target vertex group to apply weights to
            vertex_weights: Dictionary of vertex indices and their calculated weights

        Returns:
            Number of vertices removed due to zero weight
        """
        removed_vertices = 0

        for vertex_index, weight in vertex_weights.items():
            if weight > 0.0:
                target_group.add([vertex_index], weight, "REPLACE")
            else:
                # Remove vertices with zero weight from the group
                # This only happens in SUBTRACT mode or when maintain_total_weight clamps to 0
                try:
                    target_group.remove([vertex_index])
                    removed_vertices += 1
                except RuntimeError:
                    # Vertex wasn't in the group, this is normal - ignore the error
                    pass

        return removed_vertices


def matches_filter(name: str, filter_text: str) -> bool:
    """Case-insensitive partial match shared by the list display and range selection"""
    filter_text = filter_text.strip()
    return not filter_text or filter_text.lower() in name.lower()


# Set while the add-on itself writes `use` (range fill, select all, list rebuild)
# so those writes are not handled as clicks by source_use_update
_use_update_state = {"suppressed": False}


@contextmanager
def suppress_use_update():
    previous = _use_update_state["suppressed"]
    _use_update_state["suppressed"] = True
    try:
        yield
    finally:
        _use_update_state["suppressed"] = previous


# Filled in by MESH_OT_read_event_state.invoke()
_event_state = {"shift": False}


class MESH_OT_read_event_state(Operator):
    """Read the current modifier key state (used by the source list checkboxes)"""

    bl_idname = "mesh.vgm_read_event_state"
    bl_label = "Read Event State"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event) -> Set[str]:
        _event_state["shift"] = event.shift
        # Nothing to change or undo, the call is only made to read the event
        return {"CANCELLED"}


def is_shift_held() -> bool:
    """Whether Shift is held right now.

    Property update callbacks receive no event, but an operator called with
    INVOKE_DEFAULT from Python gets the window's current event state, which
    includes the modifier keys. Without a window (e.g. --background) the
    operator does not run and this returns False.
    """
    _event_state["shift"] = False
    try:
        bpy.ops.mesh.vgm_read_event_state("INVOKE_DEFAULT")
    except RuntimeError:
        return False
    return _event_state["shift"]


def handle_source_toggle(context, index: int, extend: bool) -> None:
    """React to a checkbox the user just toggled (its new value is already set)"""
    settings = context.scene.vertex_group_merger
    items = settings.source_groups

    if not 0 <= index < len(items):
        return

    item = items[index]
    new_state: bool = item.use
    filter_text: str = settings.filter_text

    # An anchor hidden by the search filter is not shown to the user,
    # so treat it as missing and fall back to a plain toggle
    anchor: int = _range_selection_state["last_clicked_index"]
    if (
        extend
        and 0 <= anchor < len(items)
        and matches_filter(items[anchor].name, filter_text)
    ):
        start_idx, end_idx = sorted((anchor, index))
        with suppress_use_update():
            for i in range(start_idx, end_idx + 1):
                # Never change groups hidden by the search filter
                if matches_filter(items[i].name, filter_text):
                    items[i].use = new_state

    # The clicked group becomes the anchor for the next Shift+Click
    _range_selection_state["last_clicked_index"] = index

    # Show the checked group as the active vertex group
    obj: Optional[Object] = context.active_object
    if new_state and obj and obj.type == "MESH":
        vg_index = obj.vertex_groups.find(item.name)
        if vg_index >= 0:
            obj.vertex_groups.active_index = vg_index


def source_use_update(self, context) -> None:
    """Called for every checkbox click, including each group passed while dragging"""
    if _use_update_state["suppressed"]:
        return

    items = context.scene.vertex_group_merger.source_groups
    index = next((i for i, item in enumerate(items) if item.name == self.name), -1)
    handle_source_toggle(context, index, extend=is_shift_held())


class VertexGroupItem(PropertyGroup):
    """Source vertex group item"""

    name: StringProperty(name="Name", default="")
    # Drawn as a plain property checkbox so Blender's drag-toggle keeps working;
    # Shift+Click is detected inside the update callback
    use: BoolProperty(
        name="Use",
        description="Merge this group into the target (Shift+Click: apply to the range from the previously clicked group, drag: toggle several groups)",
        default=False,
        update=source_use_update,
    )


class MESH_UL_merge_source_groups(UIList):
    """Source vertex groups list UI"""

    def draw_item(
        self,
        context,
        layout,
        data,
        item,
        icon,
        active_data,
        active_propname,
        index: int,
    ) -> None:
        icon_value: str = "CHECKBOX_HLT" if item.use else "CHECKBOX_DEHLT"

        if self.layout_type not in {"DEFAULT", "COMPACT"}:
            layout.alignment = "CENTER"
            layout.prop(item, "use", text="", icon=icon_value, emboss=False)
            return

        # Default layout handling
        row = layout.row()
        row.prop(item, "use", text="", icon=icon_value, emboss=False)
        row.label(text=item.name, translate=False)

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        shown, hidden = self.bitflag_filter_item, 0

        # Blender still applies the built-in "invert" flag on top of these flags,
        # but its toggle is no longer drawn (see draw_filter), so cancel out any
        # value left over from older versions to keep the list matching the search
        if self.use_filter_invert:
            shown, hidden = hidden, shown

        flt_flags = [
            shown if matches_filter(item.name, data.filter_text) else hidden
            for item in items
        ]

        # Same for the built-in "reverse" flag: Blender reverses whatever order
        # is returned here, so return a reversed order to keep the list as is
        flt_neworder: List[int] = []
        if self.use_filter_sort_reverse:
            flt_neworder = [len(items) - 1 - i for i in range(len(items))]

        return flt_flags, flt_neworder

    def draw_filter(self, context, layout) -> None:
        # The built-in name filter and sort options do not apply to this list;
        # searching is done with the field drawn above the list in the panel
        layout.prop(
            context.scene.vertex_group_merger,
            "filter_text",
            text="",
            icon="VIEWZOOM",
        )


class MESH_OT_toggle_all_source_groups(Operator):
    """Select all shown source groups, or clear all selections if any group is selected"""

    bl_idname = "mesh.toggle_all_source_groups"
    bl_label = "Toggle All Source Groups"
    bl_options = {"UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context) -> bool:
        settings = context.scene.vertex_group_merger
        # Clearing needs a selection, selecting needs at least one shown group
        return any(
            item.use or matches_filter(item.name, settings.filter_text)
            for item in settings.source_groups
        )

    @classmethod
    def description(cls, context, properties) -> str:
        settings = context.scene.vertex_group_merger
        if any(item.use for item in settings.source_groups):
            message = "Clear all source group selections (including groups hidden by the search)"
        else:
            message = "Select all source groups shown in the list"
        return bpy.app.translations.pgettext_tip(message)

    def execute(self, context) -> Set[str]:
        settings = context.scene.vertex_group_merger
        items = settings.source_groups

        # Like a mail client's header checkbox: clear when anything is selected
        # (hidden groups included, matching the selected count), otherwise
        # select only the groups the search leaves visible
        with suppress_use_update():
            if any(item.use for item in items):
                for item in items:
                    item.use = False
            else:
                for item in items:
                    if matches_filter(item.name, settings.filter_text):
                        item.use = True

        # The previous anchor no longer relates to the current selection
        _range_selection_state["last_clicked_index"] = -1

        return {"FINISHED"}


def generate_vertex_group_name(obj) -> str:
    """Generate a default vertex group name following Blender's naming convention."""
    base = "Group"
    names = {vg.name for vg in obj.vertex_groups}
    if base not in names:
        return base
    i = 1
    while f"{base}.{i:03d}" in names:
        i += 1
    return f"{base}.{i:03d}"


class MESH_OT_add_target_vertex_group(Operator):
    """Add a new vertex group and set it as the merge target"""

    bl_idname = "mesh.add_target_vertex_group"
    bl_label = "Add Target Vertex Group"
    bl_options = {"REGISTER", "UNDO"}

    group_name: StringProperty(
        name="Name",
        description="Name of the new vertex group",
        default="",
    )

    @classmethod
    def poll(cls, context) -> bool:
        obj = context.active_object
        return obj is not None and obj.type == "MESH"

    def invoke(self, context, event) -> Set[str]:
        self.group_name = generate_vertex_group_name(context.active_object)
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context) -> Set[str]:
        obj = context.active_object
        settings = context.scene.vertex_group_merger

        name = self.group_name.strip()
        if not name:
            name = generate_vertex_group_name(obj)
        vg = obj.vertex_groups.new(name=name)
        settings.target_group = vg.name

        return {"FINISHED"}


class MESH_OT_update_source_groups_list(Operator):
    """Update source groups list safely"""

    bl_idname = "mesh.update_source_groups_list"
    bl_label = "Update Source Groups List"
    bl_options = {"INTERNAL"}

    def execute(self, context) -> Set[str]:
        update_source_groups(self, context)
        return {"FINISHED"}


def active_source_index_update(self, context) -> None:
    """Update active vertex group when list item is selected"""
    obj: Optional[Object] = context.active_object
    if not obj or obj.type != "MESH":
        return

    settings = context.scene.vertex_group_merger
    index: int = settings.active_source_index

    if index < 0 or index >= len(settings.source_groups):
        return

    selected_name: str = settings.source_groups[index].name

    # Find that group in standard list and make it active
    for i, vg in enumerate(obj.vertex_groups):
        if vg.name == selected_name:
            obj.vertex_groups.active_index = i
            break


class VertexGroupMergerSettings(PropertyGroup):
    """Vertex Group Merger Settings"""

    source_groups: CollectionProperty(type=VertexGroupItem)
    active_source_index: IntProperty(update=active_source_index_update)

    # Object the source list was built for (name_full), stored next to the list
    # so undo and file load keep both consistent
    source_object: StringProperty(
        name="Source Object",
        description="Object the source group list was built for",
        default="",
        options={"HIDDEN"},
    )

    # Redefined in register() with update callback
    target_group: StringProperty(
        name="Target Group",
        description="Selected groups will be merged into this group",
        default="",
    )

    maintain_total_weight: BoolProperty(
        name="Maintain Total Weight ≤ 1.0",
        description="Adjust merged weights so total does not exceed 1.0",
        default=False,
    )

    keep_source_groups: BoolProperty(
        name="Keep Source Groups",
        description="Keep source groups after merging (do not delete them)",
        default=False,
    )

    operation_mode: EnumProperty(
        name="Operation Mode",
        description="How to merge vertex groups",
        items=[
            ("ADD", "Add", "Add source groups to target"),
            (
                "SUBTRACT",
                "Subtract",
                "Subtract source groups from target (vertices with zero weight will be removed)",
            ),
        ],
        default="ADD",
    )

    filter_text: StringProperty(
        name="Search",
        description="Show only source groups whose name contains this text",
        default="",
        options={"TEXTEDIT_UPDATE"},
    )


def rebuild_source_groups(scene, obj: Object) -> None:
    """Rebuild the scene's source list from the object's vertex groups"""
    settings = scene.vertex_group_merger

    # Indices change on rebuild, so the range selection anchor is no longer valid
    _range_selection_state["last_clicked_index"] = -1

    settings.source_object = obj.name_full
    settings.source_groups.clear()

    with suppress_use_update():
        for vg in obj.vertex_groups:
            if vg.name == settings.target_group:
                continue

            item = settings.source_groups.add()
            item.name = vg.name
            item.use = False


def update_source_groups(self, context) -> None:
    """Update source groups list"""
    obj: Optional[Object] = context.active_object
    if not obj or obj.type != "MESH":
        return

    rebuild_source_groups(context.scene, obj)


_rebuild_state = {"pending": False}


def schedule_source_list_rebuild(context) -> None:
    """Rebuild the list for the panel's scene and object from a timer.

    Draw code may not change data, so the rebuild runs right after the draw.
    The scene and object are captured here instead of read from the timer's
    context, so the rebuilt list always matches what the panel checks against.
    """
    obj: Optional[Object] = context.active_object
    if _rebuild_state["pending"] or not obj or obj.type != "MESH":
        return

    scene = context.scene
    _rebuild_state["pending"] = True

    def timer_update():
        _rebuild_state["pending"] = False
        try:
            rebuild_source_groups(scene, obj)
        except ReferenceError:
            # The scene or object was removed (or replaced by undo) meanwhile;
            # the next draw schedules a new rebuild if one is still needed
            return None
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()
        return None

    bpy.app.timers.register(timer_update, first_interval=0.01)


def source_list_is_current(context) -> bool:
    """Whether the source list was built for the active object and still matches it.

    The list is only rebuilt when the panel is drawn, so it goes stale when the
    active object or its vertex groups change while the panel is not visible.
    """
    obj: Optional[Object] = context.active_object
    if not obj or obj.type != "MESH":
        return False

    settings = context.scene.vertex_group_merger
    if settings.source_object != obj.name_full:
        return False

    expected_names = [
        vg.name for vg in obj.vertex_groups if vg.name != settings.target_group
    ]
    return [item.name for item in settings.source_groups] == expected_names


def needs_update(context) -> bool:
    """Simple check if source groups list needs updating"""
    global _last_object_id, _last_target_group, _last_vg_names

    obj = context.active_object
    if not obj or obj.type != "MESH":
        return False

    settings = context.scene.vertex_group_merger

    # Check if object, target group, or vertex group composition changed
    current_object_id = obj.as_pointer()
    current_target_group = settings.target_group
    current_vg_names = tuple(vg.name for vg in obj.vertex_groups)

    if (
        _last_object_id != current_object_id
        or _last_target_group != current_target_group
        or _last_vg_names != current_vg_names
    ):
        _last_object_id = current_object_id
        _last_target_group = current_target_group
        _last_vg_names = current_vg_names
        return True

    return False


class VIEW3D_PT_vertex_group_merger(Panel):
    """Vertex Group Merger Panel"""

    bl_label = "Vertex Group Merger"
    bl_idname = "VIEW3D_PT_vertex_group_merger"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Edit"

    _prev_active_object: Optional[Object] = None

    @classmethod
    def poll(cls, context) -> bool:
        return (
            context.object
            and context.object.type == "MESH"
            and len(context.object.vertex_groups) > 1
        )

    def draw(self, context) -> None:
        layout = self.layout
        settings = context.scene.vertex_group_merger
        obj: Object = context.active_object

        # Safety check for valid object
        if not obj or obj.type != "MESH" or not hasattr(obj, "vertex_groups"):
            layout.label(
                text=bpy.app.translations.pgettext(
                    "Select a mesh object with vertex groups"
                )
            )
            return

        # Rebuild when the object, target or vertex groups changed, and also
        # whenever the list does not belong to the active object (e.g. after the
        # object was renamed), so the merge operator's stale-list check can pass
        if needs_update(context) or not source_list_is_current(context):
            schedule_source_list_rebuild(context)

        # Target group selection
        row = layout.row(align=True)
        row.prop_search(
            settings,
            "target_group",
            context.active_object,
            "vertex_groups",
            text=bpy.app.translations.pgettext("Target Group"),
        )
        row.operator("mesh.add_target_vertex_group", text="", icon="ADD")

        # Operation mode selection
        row = layout.row()
        row.prop(settings, "operation_mode", expand=True)

        # Source groups list
        box = layout.box()

        # Checked groups stay checked (and are merged) even when hidden by the
        # search filter, so always show how many are selected in total
        selected_count = sum(1 for item in settings.source_groups if item.use)
        row = box.row()
        # Header checkbox above the list's checkbox column (select all / clear all).
        # Blender has no "partially checked" icon, so any selection shows as checked.
        # An aligned sub-row drops the item spacing between checkbox and label
        head = row.row(align=True)
        head.operator(
            MESH_OT_toggle_all_source_groups.bl_idname,
            text="",
            icon="CHECKBOX_HLT" if selected_count else "CHECKBOX_DEHLT",
            emboss=False,
        )
        head.label(text=bpy.app.translations.pgettext("Select Source Groups"))
        sub = row.row()
        sub.alignment = "RIGHT"
        sub.label(
            text=bpy.app.translations.pgettext("{count} selected").format(
                count=selected_count
            )
        )

        box.prop(
            settings,
            "filter_text",
            text="",
            icon="VIEWZOOM",
            # Blender translates the placeholder itself
            placeholder="Search",
        )

        row = box.row()

        # Draw UI list
        row.template_list(
            "MESH_UL_merge_source_groups",
            "",
            settings,
            "source_groups",
            settings,
            "active_source_index",
            rows=5,
        )

        # Options
        row = layout.row()
        row.prop(settings, "maintain_total_weight")

        row = layout.row()
        row.prop(settings, "keep_source_groups")

        # Merge button
        row = layout.row()
        row.scale_y = 1.5
        row.operator(
            "mesh.merge_vertex_groups",
            text=bpy.app.translations.pgettext("Merge Selected Groups"),
        )
        row.enabled = bool(settings.target_group)

        # Toggle weight paint mode button
        if obj.mode == "WEIGHT_PAINT":
            return

        row = layout.row()
        row.operator(
            "paint.weight_paint_toggle",
            text=bpy.app.translations.pgettext("Switch to Weight Paint Mode"),
        )


def target_group_update(self, context) -> None:
    """Update source list when target group changes"""

    # Schedule list update via timer to avoid draw context issues
    def timer_update():
        bpy.ops.mesh.update_source_groups_list()
        return None

    bpy.app.timers.register(timer_update, first_interval=0.01)


# Class registration/unregistration
classes: List[Any] = [
    VertexGroupItem,
    MESH_UL_merge_source_groups,
    MESH_OT_update_source_groups_list,
    MESH_OT_read_event_state,
    MESH_OT_toggle_all_source_groups,
    MESH_OT_add_target_vertex_group,
    VertexGroupMergerSettings,
    MESH_OT_merge_vertex_groups,
    VIEW3D_PT_vertex_group_merger,
]


def register() -> None:
    # Register translations
    bpy.app.translations.register(__package__, translations_dict)

    for cls in classes:
        bpy.utils.register_class(cls)

    for handlers in _anchor_reset_handlers:
        if reset_range_anchor not in handlers:
            handlers.append(reset_range_anchor)

    # Add callback for target group selection change
    VertexGroupMergerSettings.target_group = StringProperty(
        name="Target Group",
        description="Selected groups will be merged into this group",
        default="",
        update=target_group_update,
    )

    bpy.types.Scene.vertex_group_merger = PointerProperty(
        type=VertexGroupMergerSettings
    )


def unregister() -> None:
    # Unregister translations
    bpy.app.translations.unregister(__package__)

    for handlers in _anchor_reset_handlers:
        if reset_range_anchor in handlers:
            handlers.remove(reset_range_anchor)

    del bpy.types.Scene.vertex_group_merger

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
