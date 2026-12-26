###############
# Qiyas Sadıqov CC
###############

from django.contrib import admin
from django.utils.text import capfirst

from . import conf

GUESSES = [
    (("push",), "smartphone"),
    (("user", "member", "account", "profile", "staff", "person", "people"), "users"),
    (("group", "role", "permission"), "shield"),
    (("customer", "client", "contact", "lead"), "circle-user"),
    (("order", "invoice", "receipt", "purchase"), "receipt"),
    (("product", "item", "sku", "inventory", "stock"), "package"),
    (("category", "folder", "collection"), "folder"),
    (("tag", "label", "keyword"), "tag"),
    (("payment", "transaction", "charge", "refund"), "credit-card"),
    (("ship", "delivery", "shipment", "courier"), "truck"),
    (("post", "article", "page", "blog", "story", "news"), "newspaper"),
    (("comment", "message", "chat", "review", "feedback"), "message-square"),
    (("image", "photo", "media", "file", "upload", "asset", "document"), "image"),
    (("setting", "config", "option", "preference"), "settings"),
    (("log", "event", "audit", "history", "activity"), "activity"),
    (("task", "job", "schedule", "cron", "queue"), "list-checks"),
    (("site", "domain", "redirect", "url", "link"), "globe"),
    (("email", "mail", "newsletter", "subscriber"), "mail"),
    (("notification", "alert"), "bell"),
    (("project", "workspace", "team"), "briefcase"),
    (("token", "key", "secret", "session", "auth"), "key-round"),
    (("country", "city", "location", "address", "region"), "map-pin"),
    (("coupon", "discount", "promo", "voucher"), "ticket-percent"),
    (("report", "metric", "stat", "analytic"), "chart-line"),
    (("plan", "subscription", "price", "billing"), "wallet"),
    (("course", "lesson", "student", "teacher", "class"), "graduation-cap"),
    (("event", "booking", "reservation", "appointment"), "calendar"),
]


def guess_icon(*names):
    joined = " ".join(n.lower() for n in names if n)
    for words, icon in GUESSES:
        if any(w in joined for w in words):
            return icon
    return "box"


def model_icon(app_label, model_name):
    icons = conf.get("SIDEBAR").get("icons") or {}
    return (
        icons.get(f"{app_label}.{model_name}")
        or icons.get(app_label + "." + model_name.lower())
        or guess_icon(model_name)
    )


def app_icon(app_label):
    icons = conf.get("SIDEBAR").get("icons") or {}
    return icons.get(app_label) or {"auth": "shield", "sites": "globe", "admin": "activity"}.get(app_label, "layers")


def available_apps(request, context=None):
    if context is not None:
        apps = context.get("available_apps")
        if apps is not None:
            return apps
    site = getattr(request, "_cc_admin_site", None) or admin.site
    try:
        return site.get_app_list(request)
    except Exception:
        return []


def _allowed(item, request):
    permission = item.get("permission")
    if permission is None:
        return True
    return conf.rule(permission, request)


def _badge(item, request):
    badge = item.get("badge")
    if badge is None:
        return None
    value = conf.call(badge, request) if callable(badge) or "." in str(badge) else badge
    if value in (None, "", 0):
        return None
    return value


def _mark_active(groups, path):
    best = None
    for group in groups:
        for item in group["items"]:
            url = item.get("url") or ""
            if not url or url.startswith(("http", "#")):
                continue
            within = any(path.startswith(root) for root in item.get("roots", ()))
            if path == url or within or (url != "/" and path.startswith(url) and url.count("/") > 2):
                if best is None or len(url) > len(best.get("url", "")):
                    best = item
    if best:
        best["active"] = True
        for group in groups:
            if best in group["items"]:
                group["active"] = True


def _model_item(app, model, url):
    return {
        "title": capfirst(model.get("name", "")),
        "icon": model_icon(app["app_label"], model.get("object_name", "")),
        "url": url,
        "add_url": model.get("add_url"),
        "model": f"{app['app_label']}.{model.get('object_name', '').lower()}",
        "badge": None,
    }


def _app_item(app, models):
    icons = conf.get("SIDEBAR").get("icons") or {}
    return {
        "title": app.get("name", ""),
        "icon": icons.get(app["app_label"]) or "globe",
        "url": models[0][1],
        "roots": [url for _, url in models],
        "badge": None,
    }


def app_groups(request):
    found = []
    for spec in conf.get("SIDEBAR").get("app_groups") or []:
        spec = conf.evaluate(spec, request)
        if spec and spec.get("apps"):
            found.append(spec)
    return found


def _merged(request, apps, seen):
    groups = []
    taken = set()
    by_label = {app["app_label"]: app for app in apps}
    for spec in app_groups(request):
        labels = [label for label in spec["apps"] if label in by_label]
        taken.update(labels)
        if not _allowed(spec, request):
            continue
        items = []
        for label in labels:
            app = by_label[label]
            models = [(m, m.get("admin_url") or m.get("add_url")) for m in app.get("models", [])]
            models = [(m, url) for m, url in models if url and url not in seen]
            if not models:
                continue
            if spec.get("compact"):
                items.append(_app_item(app, models))
            else:
                items.extend(_model_item(app, m, url) for m, url in models)
        if items:
            title = spec.get("title", "")
            groups.append(
                {
                    "title": title,
                    "icon": spec.get("icon") or "layers",
                    "collapsible": True,
                    "collapsed": bool(spec.get("collapsed")),
                    "items": items,
                    "key": spec.get("key") or (title or "apps").lower().replace(" ", "-"),
                }
            )
    return groups, taken


def build(request, context=None):
    sidebar = conf.get("SIDEBAR")
    groups = []
    for spec in sidebar.get("navigation") or []:
        spec = conf.evaluate(spec, request)
        if not spec or not _allowed(spec, request):
            continue
        items = []
        for raw in spec.get("items", []):
            if not _allowed(raw, request):
                continue
            items.append(
                {
                    "title": raw.get("title", ""),
                    "icon": raw.get("icon") or "dot",
                    "url": conf.link(raw.get("link"), request),
                    "badge": _badge(raw, request),
                    "badge_key": f"nav:{conf.link(raw.get('link'), request)}" if raw.get("badge") is not None else "",
                    "badge_variant": raw.get("badge_variant", "accent"),
                    "external": str(raw.get("link", "")).startswith("http"),
                    "active": bool(conf.evaluate(raw.get("active"), request)) if raw.get("active") is not None else False,
                }
            )
        if items:
            groups.append(
                {
                    "title": spec.get("title", ""),
                    "icon": spec.get("icon") or "layers",
                    "collapsible": spec.get("collapsible", False),
                    "items": items,
                    "key": spec.get("key") or (spec.get("title") or "nav").lower().replace(" ", "-"),
                }
            )
    if sidebar.get("show_all_applications"):
        seen = {item["url"] for group in groups for item in group["items"]}
        apps = available_apps(request, context)
        merged, taken = _merged(request, apps, seen)
        groups.extend(merged)
        for app in apps:
            if app["app_label"] in taken:
                continue
            items = []
            for model in app.get("models", []):
                url = model.get("admin_url") or model.get("add_url")
                if url and url not in seen:
                    items.append(_model_item(app, model, url))
            if items:
                groups.append(
                    {
                        "title": app.get("name", ""),
                        "icon": app_icon(app["app_label"]),
                        "collapsible": True,
                        "items": items,
                        "key": app["app_label"],
                    }
                )
    _mark_active(groups, request.path)
    return groups


def model_entries(request, context=None):
    entries = []
    for app in available_apps(request, context):
        for model in app.get("models", []):
            entries.append(
                {
                    "title": capfirst(model.get("name", "")),
                    "app": app.get("name", ""),
                    "icon": model_icon(app["app_label"], model.get("object_name", "")),
                    "url": model.get("admin_url") or "",
                    "add_url": model.get("add_url") or "",
                    "key": f"{app['app_label']}.{model.get('object_name', '').lower()}",
                }
            )
    return entries


def tabs(request, opts=None):
    found = []
    for spec in conf.get("TABS") or []:
        models = [m.lower() for m in spec.get("models", [])]
        pages = spec.get("pages", [])
        hit = False
        if opts is not None and f"{opts.app_label}.{opts.model_name}" in models:
            hit = True
        if any(request.path.startswith(conf.link(p, request)) for p in pages):
            hit = True
        if not hit:
            continue
        for raw in spec.get("items", []):
            if not _allowed(raw, request):
                continue
            url = conf.link(raw.get("link"), request)
            found.append(
                {
                    "title": raw.get("title", ""),
                    "icon": raw.get("icon"),
                    "url": url,
                    "badge": _badge(raw, request),
                    "badge_key": f"tab:{url}" if raw.get("badge") is not None else "",
                    "active": bool(conf.evaluate(raw.get("active"), request))
                    if raw.get("active") is not None
                    else request.get_full_path() == url or request.path == url,
                }
            )
        if found and not any(t["active"] for t in found):
            for t in found:
                if t["url"].split("?")[0] == request.path and "?" not in t["url"]:
                    t["active"] = True
        break
    return found or _compact_tabs(request, opts)


def _compact_tabs(request, opts):
    if opts is None or not any(spec.get("compact") and opts.app_label in spec["apps"] for spec in app_groups(request)):
        return []
    app = next((a for a in available_apps(request) if a["app_label"] == opts.app_label), None)
    models = [m for m in (app or {}).get("models", []) if m.get("admin_url")]
    if len(models) < 2:
        return []
    return [
        {
            "title": capfirst(m.get("name", "")),
            "icon": None,
            "url": m["admin_url"],
            "badge": None,
            "badge_key": "",
            "active": m.get("object_name", "").lower() == opts.model_name,
        }
        for m in models
    ]


def badges(request):
    found = {}
    for spec in conf.get("SIDEBAR").get("navigation") or []:
        spec = conf.evaluate(spec, request)
        if not spec or not _allowed(spec, request):
            continue
        for raw in spec.get("items", []):
            if raw.get("badge") is not None and _allowed(raw, request):
                found[f"nav:{conf.link(raw.get('link'), request)}"] = _badge(raw, request)
    for spec in conf.get("TABS") or []:
        for raw in spec.get("items", []):
            if raw.get("badge") is not None and _allowed(raw, request):
                found[f"tab:{conf.link(raw.get('link'), request)}"] = _badge(raw, request)
    return {key: (str(value) if value is not None else "") for key, value in found.items()}
