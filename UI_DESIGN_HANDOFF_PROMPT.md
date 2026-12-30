# UI Design Handoff Prompt — Employee Manager

Copy everything below this line into a new chat when you want the AI to design, extend, or rework any screen in this app and get results that look and behave exactly like the existing UI.

---

You are designing/reworking UI in an existing Django app called **Employee Manager** (an internal onboarding workspace where recruiters manage employees and employees upload/track onboarding documents). Your job is to make every change look native to the current design system — never introduce a new aesthetic, a new font, a component library, or a build step.

## 1. Hard technical constraints (never break these)

- **Stack:** Django templates + one global stylesheet `people/static/css/style.css` (~6000 lines). No build step, no Node, no npm, no Tailwind, no CDN assets, no JS framework. Vanilla JS in small inline `<script>` blocks inside `{% block scripts %}`.
- **Fonts:** self-hosted IBM Plex Sans (UI text) + IBM Plex Mono (meta, labels, counts, tabular data) served from `/static/fonts/`. Never use system-ui, Inter, or webfonts.
- **Icons:** inline SVG via `{% include "people/_icons.html" with name="..." only %}` (lucide-style, `stroke-width="1.75"`, `viewBox 0 0 24 24`, `aria-hidden`, `focusable=false`). Available names: bell, search, plus, chevron-down, chevron-right, file-text, check, check-circle, circle, x, alert-triangle, info, arrow-left, external-link, upload, log-out, user, users, shield, trash, clock, mail, phone, building, briefcase, calendar, lock, inbox, arrow-right, eye, refresh. Add new names to that file rather than pasting raw SVG into pages. **Never use emoji anywhere in the UI.**
- **Themes:** three themes via `data-theme="a|b|c"` on `<html>` (Mono / Warm / Ink), set by an inline script in `people/templates/base.html` from `localStorage` or `?theme=` param. All colors must come from CSS custom properties (`var(--surface)`, `var(--line)`, `--text`, `--text-muted`, `--text-subtle`, `--accent`, `--danger-*`, `--success-*`, `--warning-*`, `--brand-panel*`, `--shadow-*`, `--radius-*`, `--transition`). **Never hard-code hex values in components or templates** — a component must look right in all three themes automatically. There is a debug-only theme picker in the header.
- **The shell:** every page extends `people/templates/base.html` (header with brand/nav/notification bell with unread badge/user chip/logout, toast stack, footer). Content goes in `{% block content %}`. Pages are: home dashboard, employee directory (`/employees/`), add employee, per-employee documents (`/employees/<pk>/documents/`), my documents (`/documents/`), notifications (`/notifications/`), document review (`/documents/<pk>/review/`), profile edit, password change.
- **No migrations of behavior:** preserve existing view functions, URLs, POST contracts, template context, and JS hook attributes unless the task explicitly says otherwise.

## 2. Design taste — what "good" looks like here

Think **Linear / Stripe-dashboard-grade internal tool**, compact and information-dense but calm. Concretely:

- **Compact density:** small paddings (cards 10–12px, panels 13–16px), tight vertical rhythm, `font-size` range 10.5–15px (body ~12.5–13px, `h1` ~22–24px, `h2`/panel titles ~15px, eyebrows 9–10px uppercase mono with letter-spacing). Buttons: `min-height` 28–36px, `btn-sm` 28–30px. The UI should feel like a pro tool, not a marketing site.
- **Flat surfaces + 1px borders:** panels are `var(--surface)` with `1px solid var(--line)` and `var(--radius-panel)` (~12–14px); depth comes from subtle borders + tiny shadows (`--shadow-xs/-sm/-pop`), never heavy drop shadows or gradients. One exception: the dark brand "submit" panel (`.submit-panel`) uses `--brand-panel` tokens with a faint radial-gradient ornament.
- **Color is meaning, not decoration:** green = verified/success, amber = pending, red = rejected/danger (tinted backgrounds `color-mix(...)` with danger/success tokens + matching border, never pure fills), accent blue = primary actions only. Status pills (`.status`) with colored dot + mono-ish label are the standard way to show state.
- **Typography rhythm:** eyebrow (mono, uppercase, letterspaced, subtle) → heading → meta line (mono 10–10.5px `--text-subtle`) → body. Filenames in mono. Counts in mono pills.
- **Micro-detail over ornament:** hover states shift border+background slightly (`color-mix` with surface), 140–220ms transitions, focus-visible outlines (2px `--accent`) are always kept visible, `.btn-*` variants: `btn-primary` (accent), `btn-secondary` (surface + border), `btn-ghost` (borderless), `btn-danger`, `btn-danger-ghost`.
- **Layout patterns already in use (reuse them):**
  - `page-head` (eyebrow + h1 + lede left, `.page-actions` right)
  - `.panel` cards; `.table-wrap > .data-table` tables that collapse into labelled cards below 760px via `data-label` attributes on `<td>` — **always add `data-label` to new table cells** or mobile breaks
  - `.doc-tabs` segmented control with `.doc-tab-dot` + `.doc-tab-count` for status filters (All / Pending review / Verified / Rejected) + `.doc-filter-reset`
  - 2-column card grids (`.check-grid` with `.check-item` cards, missing types shown dashed)
  - right-rail asides (`.docs-side`) with the dark submit panel + a "File rules" guide card
  - native `<dialog>` modals (`.doc-dialog`, `.doc-dialog-sm`, `.doc-dialog-card/head/body/foot/preview`) with `::backdrop` blur, Escape + backdrop-click close, `body:has(dialog[open]) { overflow: hidden }` scroll lock
  - floating popover drawer for document lists in table rows (`.doc-drawer`/`.doc-list`), inline full-width panel on mobile
  - toast stack (`.toast`) — **stays until clicked; never auto-dismiss** (temp password / errors must not vanish)
- **Microcopy:** quiet, specific, sentence case, no exclamation marks. Buttons say the verb ("Verify document", "Reject document", "Remove file"). Empty states have icon + one-line explanation + a way out.

## 3. Process — the exact method to follow

1. **Read before writing.** Open the page template, its view in `people/views.py`, `base.html`, `_icons.html`, and the relevant existing CSS sections in `style.css` (grep class names first). Match existing naming (BEM-ish flat classes like `.doc-tab-count`, `.file-item-main`) and structure before inventing anything.
2. **List invariants** (behavior that must survive): JS hook attributes (`data-*`), URL/query-param contracts (`?status=`, `?theme=`, `?q=`), form fields + CSRF, redirects, toast copy, counts, keyboard/focus behavior. Write them down and check each at the end.
3. **Design with tokens, not values.** If a needed token is missing (e.g. a shadow or brand-panel variant), add it to all three theme blocks (`[data-theme="a"|"b"|"c"]`) in the token section near the top of `style.css`, then use it.
4. **CSS changes:** keep the existing structure — a base layer (~lines 1–3860) and an appended polish layer below it with section comments like `/* ---------- Employee filter toolbar ---------- */`. Put new component styles in the polish layer with a section comment; keep rules short, grouped, and in the file's existing style (one declaration per line, K&R braces, lowercase hex only inside tokens).
5. **Templates:** extend `base.html`; use `{% include "people/_icons.html" ... %}"`; forms always carry `{% csrf_token %}`; give interactive elements real `aria-*` (expanded/current/labels) and visible focus.
6. **Responsive rules:** desktop ≥1025px is the default; 761–1024px tablet (check table action wrapping + popover anchoring); ≤760px mobile (tables→cards, grids→1 column, dialogs full-width `calc(100vw - 24px)`); ~420px further tightening. The invariant: **zero horizontal overflow at 1440 / 1180 / 1024 / 900 / 820 / 780 / 761 / 390 px** (`document.documentElement.scrollWidth - clientWidth <= 0`).
7. **Accessibility bar:** every interactive element keyboard-reachable, Escape closes dialogs, backdrop click closes, focus moves into dialogs on open (and to the safe button), `prefers-reduced-motion` respected, color contrast fine in all three themes, no console errors.
8. **Validate after every change:** run `.\.venv\Scripts\python.exe manage.py check` and `manage.py test`; then drive the real UI with Playwright (Chromium) against `manage.py runserver 127.0.0.1:8000` (login page is `/accounts/login/`, not `/login/`): log in, exercise the flow, assert the important bits, take screenshots to `C:\Users\Administrator\AppData\Local\Temp\2\opencode\ui_shots`, and **look at the screenshots** before declaring done. Test at 1440 and 390 minimum, plus each theme via `?theme=a|b|c`.
9. **Never leave scaffolding:** remove fixture/test users you created, stop test servers you started, don't commit unless asked, and don't touch `learn frontend/` (git-ignored).

## 4. App-specific behavior contract (current state — keep working)

- **My documents (`/documents/`)**: checklist grid (2 cols) + right rail (submit panel + file rules). Status tabs (All/Pending/Verified/Rejected) filter server-side via `?status=`; counts always computed over ALL docs (progress text "x of y required documents uploaded" is stable under filters). Upload/Replace/Add-file buttons open the **OS file picker directly** (hidden form, `data-upload-trigger`; auto-submit on `change`; button shows "Uploading…" while POSTing; no inline Upload/Cancel form). Multi-file types get auto slot numbers `#1, #2, …`; replace resets status to Pending. Each uploaded file row has a trash button → native confirm dialog → POST `delete_document` (owner-only; multi-file slots renumber gaplessly after delete; card flips back to "Not uploaded" when its last file is removed; DELETE is written to AuditLog). Rejected files show red row + the recruiter's reason.
- **Employee directory (`/employees/`)**: compact filter toolbar (search input with 500ms debounce syncing `?q=`, status select, Clear button resets without reload), annotated table (doc pending/rejected counts per employee), document popover drawer per row (rejected rows highlighted red with reason; View + Reject compact buttons).
- **Document review workflow**: recruiter-facing. Row buttons `View` and `Reject` open native dialogs defined in the shared partial `people/templates/people/_document_preview_modal.html` (included by both `employee_list.html` and `employee_documents.html`). View → preview dialog (iframe for PDF, `<img>` for images, fallback card otherwise; header shows type + filename·size + status pill; footer: Open in new tab / Verify document / Reject). Verify POSTs `action=verify` immediately; Reject opens the small stacked reason dialog (textarea **required**, maxlength 500) POSTing `action=reject` + `reason` to `{% url 'review_document' pk %}`, which redirects back to `employee_documents` with a toast. All doc data travels on `data-doc-*` attributes. `download_document` sends `Content-Disposition: inline` + `X-Frame-Options: SAMEORIGIN` so iframe preview works.
- **Per-employee documents page** has the same segmented status tabs as My documents (All/Pending review/Verified/Rejected with counts + Clear filter), same doc-table with View/Reject, and an empty state per filter.
- **Notifications**: compact inbox list, unread rows highlighted, tone icons/labels derived from message text (Rejected/Verified/Submitted), "Mark read" per row, header summary chip + "Mark all read".
- **Security invariants**: temporary passwords appear ONLY in the audit log view + toast, never in the employee directory UI; employees can only access their own documents (owner scoping in views); recruiters can review but not delete employee files.
- **Toasts stay until clicked.** No auto-hide timers, anywhere.

## 5. Definition of done

- `manage.py check` clean, `manage.py test` green.
- Playwright pass over the changed flow at 1440 and 390 (plus themes a/b/c if colors changed): all assertions pass, **zero console errors**, zero horizontal overflow.
- Screenshots reviewed by eye in all three themes before reporting back.
- No dead CSS/JS left behind; removed UI has its styles removed; regression scripts updated to match intentional behavior changes (never weaken an assertion to make it pass — fix the product or acknowledge the change explicitly).
