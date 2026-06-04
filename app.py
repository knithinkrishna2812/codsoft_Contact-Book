import json
import html
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote_plus
from wsgiref.simple_server import make_server

BASE_DIR = Path(__file__).resolve().parent
CONTACTS_FILE = BASE_DIR / 'contacts.json'
STYLES_FILE = BASE_DIR / 'styles.css'
PORT = 8000

DEFAULT_CONTACTS = [
    {
        'id': 'mock-1',
        'name': 'Jane Cooper',
        'phone': '+1 (555) 012-3456',
        'email': 'jane.cooper@example.com',
        'address': '2118 Thornridge Cir. Syracuse, Connecticut 35624',
        'avatarColor': '#6366f1',
        'createdAt': (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
    },
    {
        'id': 'mock-2',
        'name': 'Cody Fisher',
        'phone': '+1 (555) 019-2834',
        'email': 'cody.fisher@example.com',
        'address': '3891 Ranchview Dr. Richardson, California 62639',
        'avatarColor': '#10b981',
        'createdAt': (datetime.now(timezone.utc) - timedelta(days=15)).isoformat(),
    },
    {
        'id': 'mock-3',
        'name': 'Esther Howard',
        'phone': '+1 (555) 011-9988',
        'email': 'esther.howard@example.com',
        'address': '1901 Thornridge Cir. Shiloh, Hawaii 81063',
        'avatarColor': '#f59e0b',
        'createdAt': (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(),
    },
    {
        'id': 'mock-4',
        'name': 'Guy Hawkins',
        'phone': '+1 (555) 015-4422',
        'email': 'guy.hawkins@example.com',
        'address': '4517 Washington Ave. Manchester, Kentucky 39495',
        'avatarColor': '#ec4899',
        'createdAt': (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
    },
]


def load_contacts():
    if not CONTACTS_FILE.exists():
        return [dict(contact) for contact in DEFAULT_CONTACTS]

    try:
        with CONTACTS_FILE.open('r', encoding='utf-8') as file:
            return json.load(file)
    except (ValueError, json.JSONDecodeError):
        return [dict(contact) for contact in DEFAULT_CONTACTS]


def save_contacts(contacts):
    with CONTACTS_FILE.open('w', encoding='utf-8') as file:
        json.dump(contacts, file, indent=2)


def escape(value):
    return html.escape(value or '', quote=True)


def format_date(value):
    try:
        date = datetime.fromisoformat(value)
        return date.strftime('%B %d, %Y')
    except (ValueError, TypeError):
        return value


def sorted_contacts(contacts):
    return sorted(contacts, key=lambda contact: contact.get('name', '').lower())


def filtered_contacts(contacts, query):
    if not query:
        return sorted_contacts(contacts)

    query_lower = query.strip().lower()
    cleaned_query = ''.join(ch for ch in query_lower if ch.isdigit() or ch == '+')

    def matches(contact):
        name = contact.get('name', '').lower()
        phone = contact.get('phone', '')
        cleaned_phone = ''.join(ch for ch in phone if ch.isdigit() or ch == '+')
        return (
            query_lower in name
            or cleaned_query in cleaned_phone
            or query_lower in phone.lower()
        )

    return [contact for contact in sorted_contacts(contacts) if matches(contact)]


def render_page(contacts, selected_id=None, action=None, search='', message=''):
    filtered = filtered_contacts(contacts, search)
    selected_contact = next((c for c in contacts if c.get('id') == selected_id), None)
    message_block = f'<div class="message">{escape(message)}</div>' if message else ''

    items = []
    for contact in filtered:
        active = 'selected' if contact.get('id') == selected_id else ''
        items.append(
            f'<li class="contact-item {active}">'
            f'<a href="/?id={quote_plus(contact["id"])}&search={quote_plus(search)}">'
            f'<span class="contact-name">{escape(contact["name"])}</span>'
            f'<span class="contact-phone">{escape(contact["phone"])}</span>'
            f'</a></li>'
        )

    if selected_contact:
        details_html = f'''
            <div class="detail-card">
              <h2>{escape(selected_contact['name'])}</h2>
              <p><strong>Phone:</strong> {escape(selected_contact['phone'])}</p>
              <p><strong>Email:</strong> {escape(selected_contact.get('email') or 'Not provided')}</p>
              <p><strong>Address:</strong> {escape(selected_contact.get('address') or 'Not provided')}</p>
              <p><strong>Created:</strong> {escape(format_date(selected_contact.get('createdAt', '')))}</p>
              <div class="detail-actions">
                <a class="btn" href="/?action=edit&id={quote_plus(selected_contact['id'])}&search={quote_plus(search)}">Edit</a>
                <form method="post" action="/delete" class="inline-form">
                  <input type="hidden" name="id" value="{escape(selected_contact['id'])}">
                  <input type="hidden" name="search" value="{escape(search)}">
                  <button class="btn btn-danger" type="submit">Delete</button>
                </form>
              </div>
            </div>
        '''
    else:
        details_html = '<div class="empty-state">Select a contact to see details.</div>'

    form_html = ''
    if action in ('add', 'edit'):
        form_title = 'Add Contact' if action == 'add' else 'Edit Contact'
        contact = selected_contact if action == 'edit' else {}
        hidden_id = f'<input type="hidden" name="id" value="{escape(contact.get("id", ""))}">' if action == 'edit' else ''
        form_html = f'''
            <div class="form-card">
              <h2>{form_title}</h2>
              <form method="post" action="/save">
                {hidden_id}
                <input type="hidden" name="search" value="{escape(search)}">
                <label>Full Name *</label>
                <input type="text" name="name" value="{escape(contact.get('name', ''))}" required>
                <label>Phone Number *</label>
                <input type="tel" name="phone" value="{escape(contact.get('phone', ''))}" required>
                <label>Email Address</label>
                <input type="email" name="email" value="{escape(contact.get('email', ''))}">
                <label>Address</label>
                <textarea name="address">{escape(contact.get('address', ''))}</textarea>
                <div class="form-actions">
                  <button type="submit" class="btn btn-primary">Save</button>
                  <a class="btn btn-secondary" href="/?search={quote_plus(search)}">Cancel</a>
                </div>
              </form>
            </div>
        '''

    page_html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ContactSphere</title>
  <link rel="stylesheet" href="/styles.css">
</head>
<body>
  <div class="page-shell">
    <header>
      <h1>ContactSphere</h1>
      <p>A Python-only contact manager running on localhost.</p>
    </header>
    {message_block}
    <section class="top-bar">
      <form method="get" action="/" class="search-form">
        <input type="text" name="search" value="{escape(search)}" placeholder="Search contacts by name or phone">
        <button type="submit">Search</button>
      </form>
      <div class="action-links">
        <a class="btn btn-primary" href="/?action=add&search={quote_plus(search)}">Add Contact</a>
      </div>
    </section>
    <section class="layout-grid">
      <aside class="sidebar">
        <h2>Contacts ({len(filtered)})</h2>
        <ul class="contact-list">
          {''.join(items) or '<li class="no-contacts">No contacts found.</li>'}
        </ul>
      </aside>
      <main class="main-panel">
        {form_html or details_html}
      </main>
    </section>
  </div>
</body>
</html>'''
    return page_html


def parse_request_body(environ):
    try:
        request_body_size = int(environ.get('CONTENT_LENGTH', 0))
    except (ValueError, TypeError):
        request_body_size = 0

    request_body = environ['wsgi.input'].read(request_body_size) if request_body_size else b''
    return parse_qs(request_body.decode('utf-8'), keep_blank_values=True)


def redirect(location):
    status = '303 See Other'
    headers = [('Location', location)]
    return status, headers, b''


def application(environ, start_response):
    path = environ.get('PATH_INFO', '/')
    method = environ.get('REQUEST_METHOD', 'GET')
    query = parse_qs(environ.get('QUERY_STRING', ''))
    search = query.get('search', [''])[0]
    action = query.get('action', [''])[0]
    selected_id = query.get('id', [''])[0] or None

    contacts = load_contacts()

    if path == '/styles.css':
        if STYLES_FILE.exists():
            content = STYLES_FILE.read_bytes()
            start_response('200 OK', [('Content-Type', 'text/css; charset=utf-8')])
            return [content]
        start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
        return [b'Stylesheet not found.']

    if path == '/save' and method == 'POST':
        data = parse_request_body(environ)
        name = data.get('name', [''])[0].strip()
        phone = data.get('phone', [''])[0].strip()
        email = data.get('email', [''])[0].strip()
        address = data.get('address', [''])[0].strip()
        contact_id = data.get('id', [''])[0].strip()
        search = data.get('search', [''])[0].strip()

        if not name or sum(ch.isdigit() for ch in phone) < 7:
            error_message = quote_plus('Please enter a valid name and phone number.')
            if contact_id:
                location = f'/?action=edit&id={quote_plus(contact_id)}&search={quote_plus(search)}&message={error_message}'
            else:
                location = f'/?action=add&search={quote_plus(search)}&message={error_message}'
            status, headers, body = redirect(location)
            start_response(status, headers)
            return [body]

        if contact_id:
            for contact in contacts:
                if contact.get('id') == contact_id:
                    contact.update({'name': name, 'phone': phone, 'email': email, 'address': address})
                    break
            message = 'Contact updated successfully.'
        else:
            contact_id = f'c-{int(datetime.now(timezone.utc).timestamp() * 1000)}'
            contacts.append({
                'id': contact_id,
                'name': name,
                'phone': phone,
                'email': email,
                'address': address,
                'avatarColor': '#6366f1',
                'createdAt': datetime.now(timezone.utc).isoformat(),
            })
            message = 'Contact added successfully.'

        save_contacts(contacts)
        location = f'/?id={quote_plus(contact_id)}&search={quote_plus(search)}&message={quote_plus(message)}'
        status, headers, body = redirect(location)
        start_response(status, headers)
        return [body]

    if path == '/delete' and method == 'POST':
        data = parse_request_body(environ)
        contact_id = data.get('id', [''])[0].strip()
        search = data.get('search', [''])[0].strip()
        contacts = [contact for contact in contacts if contact.get('id') != contact_id]
        save_contacts(contacts)
        location = f'/?search={quote_plus(search)}&message={quote_plus('Contact deleted successfully.')}'
        status, headers, body = redirect(location)
        start_response(status, headers)
        return [body]

    if path != '/':
        start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
        return [b'Not found']

    message = query.get('message', [''])[0]
    html_body = render_page(contacts, selected_id=selected_id, action=action, search=search, message=message)
    start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8')])
    return [html_body.encode('utf-8')]


def run():
    print(f'Running ContactSphere on http://localhost:{PORT}')
    with make_server('', PORT, application) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print('\nShutting down.')


if __name__ == '__main__':
    run()
