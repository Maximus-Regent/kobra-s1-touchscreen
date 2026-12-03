import lvgl as lv

_retired_widgets = []

def widget_event(o, fn, code):
    # Rinkhals' generated binding defaults to a class-wide callback registry.
    # Limit these callbacks to the lifetime of their widget.
    if '_callbacks' not in vars(o):
        o._callbacks = {}
    return o.add_event_cb(fn, code, None)

def release_widget_refs(_):
    # An event can replace the very widget that is dispatching it. Let LVGL
    # finish invoking the old cffi trampoline before releasing our last ref.
    _retired_widgets.clear()

def delete_widgets(obj, children_only=False):
    refs = getattr(lv, '_objects', None)
    if refs is None:
        obj.clean() if children_only else obj.delete()
        return
    deleted = []
    if children_only:
        for i in range(obj.get_child_count()):
            deleted.append(obj.get_child(i))
    else:
        deleted.append(obj)
    for child in deleted:
        for i in range(child.get_child_count()):
            deleted.append(child.get_child(i))
    if not deleted:
        return
    obj.clean() if children_only else obj.delete()
    for child in deleted:
        refs.pop(child._pointer, None)
    if not _retired_widgets:
        lv.async_call(release_widget_refs, None)
    _retired_widgets.extend(deleted)
