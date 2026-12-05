import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BRANCHES = {
    'ARU': {
        'id': 1,
        'name': 'Arusha',
        'short_code': 'ARU',
        'address': 'Bondeni Street, Opposite Mega Complex, Arusha',
    },
    'DAR': {
        'id': 2,
        'name': 'Dar es Salaam',
        'short_code': 'DAR',
        'address': 'Kariakoo, Aggrey Street, Dar es Salaam',
    },
}

COMPANY = {
    'name': 'Sadakalawe Enterprises',
    'tin': '164-334-864',
    'phone': '+255 768 596 006',
    'website': 'www.sadakalawe.com',
    'email': 'info@sadakalawe.com',
    'logo': os.path.join(BASE_DIR, 'static', 'logo.png'),
    'bank_name': 'NMB Bank',
    'bank_account': '42710089645',
}

BRAND = {
    'orange': '#F26522',
    'black': '#000000',
    'white': '#FFFFFF',
    'orange_rgb': (242, 101, 34),
    'light_orange_rgb': (255, 235, 220),
}

VAT_RATE = 18.0

DOC_TYPE_PREFIXES = {
    'invoice': 'INV',
    'proforma': 'PRO',
    'delivery_note': 'DN',
    'financing': 'FIN',
    'tradein': 'TI',
    'repair': 'REP',
    'return': 'RET',
}

DOC_TYPE_LABELS = {
    'invoice': 'Invoice',
    'proforma': 'Proforma Invoice',
    'delivery_note': 'Delivery Note',
}

# How a customer can pay — used on New/Edit Document (value, icon, label)
PAYMENT_METHODS = [
    ('cash',          'bi-cash-coin',   'Cash'),
    ('card',          'bi-credit-card', 'Card / POS'),
    ('mpesa',         'bi-phone',       'M-Pesa'),
    ('airtel_money',  'bi-phone',       'Airtel Money'),
    ('mixx_by_yas',   'bi-phone',       'Mixx by Yas'),
    ('halopesa',      'bi-phone',       'Halopesa'),
    ('bank_transfer', 'bi-bank',        'Bank Transfer'),
    ('other',         'bi-three-dots',  'Other'),
]

BRAND_CATEGORIES = ['MacBook', 'iPhone', 'Anker', 'JBL', 'Accessories', 'Other']

# Customer VIP tiers — ordered highest to lowest
VIP_TIERS = [
    {'name': 'VIP',    'min_spend': 20_000_000, 'color': '#7c3aed', 'bg': '#ede9fe', 'icon': '👑'},
    {'name': 'Gold',   'min_spend':  5_000_000, 'color': '#b45309', 'bg': '#fef3c7', 'icon': '⭐'},
    {'name': 'Silver', 'min_spend':  1_000_000, 'color': '#475569', 'bg': '#f1f5f9', 'icon': '🥈'},
    {'name': 'Bronze', 'min_spend':          0, 'color': '#92400e', 'bg': '#fdf4dc', 'icon': '🥉'},
]

# Port the local web app listens on. 8090 rather than the common 8080 so
# Sadakalawe never collides with another app running on the same Mac.
# Override with:  PORT=9000 venv/bin/python launcher.py
PORT = int(os.environ.get('PORT', '8090'))

def _load_secret_key():
    """The key that signs login cookies. Never hardcode it.

    A hardcoded key in a public repo lets anyone forge an admin session, so:
      1. use $SECRET_KEY (set from .env by systemd on the server), else
      2. fall back to a random key persisted in data/secret_key, which is
         gitignored and generated on first run for local development.
    """
    key = os.environ.get('SECRET_KEY')
    if key:
        return key

    key_file = os.path.join(BASE_DIR, 'data', 'secret_key')
    if os.path.exists(key_file):
        with open(key_file) as fh:
            saved = fh.read().strip()
        if saved:
            return saved

    generated = secrets.token_hex(32)
    os.makedirs(os.path.dirname(key_file), exist_ok=True)
    with open(key_file, 'w') as fh:
        fh.write(generated)
    os.chmod(key_file, 0o600)
    return generated


SECRET_KEY = _load_secret_key()
DATABASE = os.path.join(BASE_DIR, 'data', 'sadakalawe.db')
BACKUP_DIR = os.path.join(BASE_DIR, 'backups')

MAIL_SERVER   = os.environ.get('MAIL_SERVER',   'smtp.gmail.com')
MAIL_PORT     = int(os.environ.get('MAIL_PORT',   '465'))
MAIL_USERNAME = os.environ.get('MAIL_USERNAME',  '')
MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD',  '')
MAIL_FROM     = os.environ.get('MAIL_FROM',      '')


# "What's new" popup — shown once to every user after an update.
# To announce the next update: change 'version' and the items. Everyone sees it once.
WHATS_NEW = {
    'version': '2026-12-05',
    'title': "What's new in Sadakalawe",
    'message': (
        "Samahani sana! 🙏\n"
        "Tunaomba radhi kwa usumbufu mlioupata wiki hizi: bidhaa mpya zilikuwa hazionekani vizuri "
        "kwenye mauzo, majina ya bidhaa yalikuwa yanakatika kwenye invoice, na ilikuwa haiwezekani "
        "kuandika specification kamili. Tatizo hilo sasa limerekebishwa. Asanteni kwa uvumilivu wenu "
        "— tuendelee kuuza! 💪"
    ),
    'items': [
        ('bi-lightning-charge', 'Products show up as you type',
         'In Item Description, start typing — even one letter like "i" — and matching products appear '
         'right under the box. Use the arrow keys and Enter, or click. Type parts of words too: '
         '"ip 15 pro" finds iPhone 15 Pro. In-stock items come first.'),
        ('bi-tag', 'The real product name on every document',
         'Picking a product now writes just its name (e.g. "iPhone 15 Pro 256GB"), not '
         '"Category › Subcategory — …". Invoices, proformas and delivery notes print the full name — nothing is cut off.'),
        ('bi-card-list', 'Full specifications for every product',
         'Open a product under Products and fill in "Full specifications" — one spec per line, as many as you need. '
         'They fill in automatically under the item when you sell it, and you can still change them for that sale.'),
        ('bi-file-earmark-pdf', 'Long orders print properly',
         'Names and specs wrap on the PDF instead of being cut, and big orders carry on to a second page.'),
    ],
    'admin_items': [],
}
