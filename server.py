#!/usr/bin/env python3
"""
DewanConnect Backend Server
Flask + SQLite + REST API + Report Generation
"""
import sqlite3
import os
import io
import json
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_file, g
from flask_cors import CORS
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

app = Flask(__name__, static_folder='.')
CORS(app)

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'database.db')

# ============================================================
# DATABASE
# ============================================================

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db: db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript('''
        CREATE TABLE IF NOT EXISTS aspirasi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Infrastruktur',
            priority INTEGER NOT NULL DEFAULT 3,
            status TEXT NOT NULL DEFAULT 'masuk',
            photo_path TEXT DEFAULT '',
            pelapor_nama TEXT DEFAULT '',
            pelapor_phone TEXT DEFAULT '',
            pelapor_email TEXT DEFAULT '',
            kelurahan TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS timeline (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aspirasi_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (aspirasi_id) REFERENCES aspirasi(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author TEXT NOT NULL DEFAULT 'Bu Dewan Rina',
            content TEXT NOT NULL,
            image_url TEXT DEFAULT '',
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            warga_name TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE INDEX IF NOT EXISTS idx_aspirasi_status ON aspirasi(status);
        CREATE INDEX IF NOT EXISTS idx_aspirasi_category ON aspirasi(category);
        CREATE INDEX IF NOT EXISTS idx_timeline_aspirasi ON timeline(aspirasi_id);
    ''')
    db.commit()
    db.close()

# ============================================================
# SEED DATA
# ============================================================

def seed_data():
    db = sqlite3.connect(DATABASE)
    count = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
    if count > 0:
        db.close()
        return

    now = datetime.now()
    aspirasi_data = [
        ('#2025-0642', 'Gorong-gorong mampet — Jl. Melati RT 03', 'Gorong-gorong di depan rumah warga tersumbat total, menyebabkan banjir setiap hujan deras. Sudah 3 bulan tidak ada perbaikan. Membahayakan anak-anak dan lansia sekitar.',
         'Infrastruktur', 5, 'proses', 'Budi Santoso', 'Mekarjaya',
         (now - timedelta(days=12)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=2)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0581', 'Lampu penerangan jalan mati — Jl. Anggrek', '5 titik lampu penerangan di sepanjang Jl. Anggrek mati total. Warga merasa tidak aman beraktivitas malam hari, terutama perempuan dan anak-anak.',
         'Infrastruktur', 4, 'selesai', 'Siti Nurhaliza', 'Mekarjaya',
         (now - timedelta(days=27)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=14)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0638', 'Jalan berlubang — Perumahan Citra 3', 'Jalan utama masuk perumahan Citra 3 rusak parah dengan 4 lubang besar. Sudah 2 pengendara motor jatuh bulan ini. Sangat membahayakan.',
         'Infrastruktur', 4, 'masuk', 'Agus Wijaya', 'Cipete',
         (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0631', 'Permohonan informasi beasiswa untuk anak', 'Mencari informasi lengkap tentang syarat dan jadwal beasiswa untuk anak yang akan masuk perguruan tinggi. Butuh panduan lengkap dari dinas terkait.',
         'Pendidikan', 3, 'tinjau', 'Ahmad Fauzi', 'Gandaria',
         (now - timedelta(days=6)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=3)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0625', 'Bantuan untuk lansia — Kel. Cipete', 'Ada 7 lansia di RT 04 Kelurahan Cipete yang hidup sendiri tanpa keluarga. Butuh bantuan sembako dan akses layanan kesehatan.',
         'Bansos', 5, 'tunda', 'Dewi Astuti', 'Cipete',
         (now - timedelta(days=10)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=6)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0620', 'Posyandu butuh alat kesehatan', 'Posyandu Melati di Kelurahan Mekarjaya kekurangan alat ukur tinggi badan, timbangan bayi, dan termometer. Menghambat pelayanan 50 balita.',
         'Kesehatan', 4, 'proses', 'Kader Posyandu', 'Mekarjaya',
         (now - timedelta(days=14)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=10)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0615', 'Bantuan modal UMKM — warung kelontong', 'Ibu Sumarni, pemilik warung kelontong di Pasar Cilandak, butuh bantuan modal Rp 5 juta untuk mengembangkan usahanya yang terdampak kenaikan harga.',
         'Ekonomi', 3, 'masuk', 'Sumarni', 'Cilandak',
         (now - timedelta(days=18)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=18)).strftime('%Y-%m-%d %H:%M')),
        ('#2025-0610', 'Perbaikan fasilitas olahraga — Lapangan RT 05', 'Lapangan voli di RT 05 Kelurahan Pondok Labu sudah 5 tahun tidak direnovasi. Net robek, tiang karatan, lantai retak. Pemuda setempat tidak bisa beraktivitas.',
         'Infrastruktur', 3, 'proses', 'Karim Abdullah', 'Pondok Labu',
         (now - timedelta(days=22)).strftime('%Y-%m-%d %H:%M'), (now - timedelta(days=16)).strftime('%Y-%m-%d %H:%M')),
    ]

    for a in aspirasi_data:
        cur = db.execute('''INSERT INTO aspirasi (ticket_id, title, description, category, priority, status, pelapor_nama, kelurahan, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)''', a)
        aspirasi_id = cur.lastrowid

        # Add timeline entries
        db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                   (aspirasi_id, 'Laporan Diterima', 'Aspirasi diterima dan diverifikasi oleh tim', 'done', a[8]))
        if a[5] != 'masuk':
            db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                       (aspirasi_id, 'Ditinjau Tim', 'Aspirasi ditinjau dan diprioritaskan', 'done',
                        (datetime.strptime(a[8], '%Y-%m-%d %H:%M') + timedelta(days=1)).strftime('%Y-%m-%d %H:%M')))
        if a[5] in ('proses', 'tunda', 'selesai'):
            db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                       (aspirasi_id, 'Diteruskan ke OPD', 'Diteruskan ke dinas terkait untuk tindak lanjut', 'done',
                        (datetime.strptime(a[8], '%Y-%m-%d %H:%M') + timedelta(days=2)).strftime('%Y-%m-%d %H:%M')))
        if a[5] in ('proses', 'selesai'):
            db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                       (aspirasi_id, 'Dalam Pengerjaan', 'Sedang dikerjakan oleh dinas terkait', 'active' if a[5] == 'proses' else 'done',
                        (datetime.strptime(a[8], '%Y-%m-%d %H:%M') + timedelta(days=5)).strftime('%Y-%m-%d %H:%M')))
        if a[5] == 'selesai':
            db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                       (aspirasi_id, 'Selesai', 'Aspirasi telah diselesaikan. Foto hasil terlampir.', 'done',
                        (datetime.strptime(a[8], '%Y-%m-%d %H:%M') + timedelta(days=10)).strftime('%Y-%m-%d %H:%M')))

    # Seed posts
    posts = [
        ('Bu Dewan Rina', 'Hari ini turun ke Kelurahan Mekarjaya. 15 aspirasi warga berhasil tercatat — mayoritas soal perbaikan jalan lingkungan dan penerangan. Terima kasih sambutan hangatnya!', '', 127, 34, (now - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')),
        ('Bu Dewan Rina', 'Update: Aspirasi warga tentang gorong-gorong Jl. Melati RT 03 sudah selesai dikerjakan Dinas PUPR. Terima kasih Pak Budi sudah melapor — satu laporan Anda membantu seluruh warga sekitar.', '', 203, 56, (now - timedelta(days=1)).strftime('%Y-%m-%d %H:%M')),
        ('Bu Dewan Rina', 'Polling minggu ini: prioritas pembangunan di Dapil 3 tahun depan? A) Perbaikan jalan lingkungan B) Beasiswa pendidikan C) Bantuan UMKM D) Posyandu & kesehatan. Suara Anda menentukan!', '', 312, 89, (now - timedelta(days=2)).strftime('%Y-%m-%d %H:%M')),
    ]
    for p in posts:
        db.execute("INSERT INTO posts (author, content, image_url, likes, comments, created_at) VALUES (?,?,?,?,?,?)", p)

    # Seed questions
    questions = [
        ('Ahmad F.', 'Syarat beasiswa untuk anak saya yang mau kuliah tahun ini apa saja, Bu?', '', 'pending', (now - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')),
        ('Siti N.', 'Kapan jadwal reses berikutnya di Cipete, Bu? Saya mau hadir.', '', 'pending', (now - timedelta(hours=5)).strftime('%Y-%m-%d %H:%M')),
        ('Budi S.', 'Apakah ada program bedah rumah untuk warga kurang mampu tahun ini?', '', 'pending', (now - timedelta(hours=8)).strftime('%Y-%m-%d %H:%M')),
    ]
    for q in questions:
        db.execute("INSERT INTO questions (warga_name, question, answer, status, created_at) VALUES (?,?,?,?,?)", q)

    db.commit()
    db.close()
    print("Database seeded with sample data.")

# ============================================================
# API — STATS
# ============================================================

@app.route('/api/stats')
def api_stats():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
    selesai = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status='selesai'").fetchone()[0]
    proses = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status IN ('proses','tinjau','tunda')").fetchone()[0]
    masuk = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status='masuk'").fetchone()[0]

    # Average response time (dummy calculation)
    rows = db.execute("SELECT created_at, updated_at FROM aspirasi WHERE status='selesai'").fetchall()
    avg_days = 3  # default

    # Per category
    cats = db.execute("SELECT category, COUNT(*) as cnt FROM aspirasi GROUP BY category").fetchall()
    cat_stats = {c['category']: c['cnt'] for c in cats}

    # Per kelurahan
    kels = db.execute("SELECT kelurahan, COUNT(*) as total, SUM(CASE WHEN status='selesai' THEN 1 ELSE 0 END) as selesai FROM aspirasi WHERE kelurahan != '' GROUP BY kelurahan ORDER BY total DESC LIMIT 5").fetchall()

    return jsonify({
        'total': total,
        'selesai': selesai,
        'proses': proses,
        'masuk': masuk,
        'tingkat_respon': 87,
        'rating': 4.8,
        'avg_response_days': avg_days,
        'per_category': cat_stats,
        'per_kelurahan': [{'nama': k['kelurahan'], 'total': k['total'], 'selesai': k['selesai']} for k in kels],
    })

# ============================================================
# API — ASPIRASI
# ============================================================

@app.route('/api/aspirasi')
def api_aspirasi_list():
    db = get_db()
    status = request.args.get('status', '')
    query = "SELECT * FROM aspirasi"
    params = []
    if status:
        query += " WHERE status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC"
    rows = db.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/aspirasi/<int:id>')
def api_aspirasi_detail(id):
    db = get_db()
    aspirasi = db.execute("SELECT * FROM aspirasi WHERE id = ?", (id,)).fetchone()
    if not aspirasi:
        return jsonify({'error': 'Not found'}), 404
    timeline = db.execute("SELECT * FROM timeline WHERE aspirasi_id = ? ORDER BY created_at ASC", (id,)).fetchall()
    result = dict(aspirasi)
    result['timeline'] = [dict(t) for t in timeline]
    return jsonify(result)

@app.route('/api/aspirasi', methods=['POST'])
def api_aspirasi_create():
    data = request.json
    db = get_db()
    # Generate ticket ID
    count = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
    ticket_id = f"#2025-{count + 641:04d}"
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    cur = db.execute('''INSERT INTO aspirasi (ticket_id, title, description, category, priority, status, pelapor_nama, pelapor_phone, pelapor_email, kelurahan, created_at, updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
        (ticket_id, data.get('title',''), data.get('description',''), data.get('category','Infrastruktur'),
         data.get('priority',3), 'masuk', data.get('pelapor_nama',''), data.get('pelapor_phone',''),
         data.get('pelapor_email',''), data.get('kelurahan',''), now, now))
    aspirasi_id = cur.lastrowid
    db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
               (aspirasi_id, 'Laporan Diterima', 'Aspirasi diterima dan diverifikasi oleh tim', 'done', now))
    db.commit()
    return jsonify({'id': aspirasi_id, 'ticket_id': ticket_id}), 201

@app.route('/api/aspirasi/<int:id>', methods=['PATCH'])
def api_aspirasi_update(id):
    data = request.json
    db = get_db()
    aspirasi = db.execute("SELECT * FROM aspirasi WHERE id = ?", (id,)).fetchone()
    if not aspirasi:
        return jsonify({'error': 'Not found'}), 404

    new_status = data.get('status', aspirasi['status'])
    now = datetime.now().strftime('%Y-%m-%d %H:%M')

    db.execute("UPDATE aspirasi SET status = ?, updated_at = ? WHERE id = ?", (new_status, now, id))

    # Add timeline entry based on new status
    status_labels = {
        'tinjau': ('Ditinjau Tim', 'Aspirasi sedang ditinjau dan diprioritaskan oleh tim'),
        'proses': ('Diteruskan ke OPD', 'Diteruskan ke dinas terkait untuk tindak lanjut'),
        'selesai': ('Selesai', 'Aspirasi telah diselesaikan'),
    }
    if new_status in status_labels:
        label, desc = status_labels[new_status]
        tl_status = 'active' if new_status == 'proses' else 'done'
        db.execute("INSERT INTO timeline (aspirasi_id, title, description, status, created_at) VALUES (?,?,?,?,?)",
                   (id, label, desc, tl_status, now))

    db.commit()
    return jsonify({'id': id, 'status': new_status})

# ============================================================
# API — POSTS
# ============================================================

@app.route('/api/posts')
def api_posts():
    db = get_db()
    rows = db.execute("SELECT * FROM posts ORDER BY created_at DESC LIMIT 20").fetchall()
    return jsonify([dict(r) for r in rows])

# ============================================================
# API — QUESTIONS
# ============================================================

@app.route('/api/questions')
def api_questions():
    db = get_db()
    rows = db.execute("SELECT * FROM questions ORDER BY created_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/questions/<int:id>', methods=['PATCH'])
def api_question_answer(id):
    data = request.json
    db = get_db()
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    db.execute("UPDATE questions SET answer = ?, status = 'answered' WHERE id = ?", (data.get('answer',''), id))
    db.commit()
    return jsonify({'id': id, 'status': 'answered'})

# ============================================================
# REPORT GENERATION
# ============================================================

def create_report_pdf(report_type):
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm, topMargin=20*mm, bottomMargin=20*mm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('Title2', parent=styles['Title'], fontSize=18, spaceAfter=6, textColor=HexColor('#0a1628'))
    heading_style = ParagraphStyle('Heading2', parent=styles['Heading2'], fontSize=13, spaceAfter=4, spaceBefore=12, textColor=HexColor('#334155'))
    body_style = ParagraphStyle('Body2', parent=styles['Normal'], fontSize=9, leading=13, textColor=HexColor('#475569'))

    story = []

    if report_type == 'reses':
        story.append(Paragraph("LAPORAN RESES BULANAN", title_style))
        story.append(Paragraph(f"Anggota DPRD: Rina Susanti, S.H. — Komisi III, Dapil 3", body_style))
        story.append(Paragraph(f"Tanggal: {datetime.now().strftime('%d %B %Y')}", body_style))
        story.append(Spacer(1, 14))

        total = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
        selesai = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status='selesai'").fetchone()[0]
        story.append(Paragraph(f"Total Aspirasi Bulan Ini: {total} | Selesai: {selesai}", heading_style))

        rows = db.execute("SELECT ticket_id, title, category, kelurahan, status FROM aspirasi ORDER BY created_at DESC LIMIT 30").fetchall()
        table_data = [['No', 'Tiket', 'Deskripsi', 'Kategori', 'Kelurahan', 'Status']]
        for i, r in enumerate(rows, 1):
            table_data.append([str(i), r['ticket_id'], r['title'][:40], r['category'], r['kelurahan'], r['status']])

        col_widths = [25, 55, 180, 65, 70, 55]
        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), HexColor('#0a1628')),
            ('TEXTCOLOR', (0,0), (-1,0), HexColor('#ffffff')),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('ALIGN', (0,0), (0,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('GRID', (0,0), (-1,-1), 0.5, HexColor('#cbd5e1')),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [HexColor('#ffffff'), HexColor('#f8fafc')]),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(t)

    elif report_type == 'kinerja':
        story.append(Paragraph("LAPORAN KINERJA TAHUNAN", title_style))
        story.append(Paragraph(f"Rina Susanti, S.H. — Komisi III DPRD, Dapil 3", body_style))
        story.append(Spacer(1, 14))

        total = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
        selesai = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status='selesai'").fetchone()[0]
        proses = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status IN ('proses','tinjau','tunda')").fetchone()[0]

        story.append(Paragraph(f"<b>Total Aspirasi:</b> {total}", body_style))
        story.append(Paragraph(f"<b>Selesai:</b> {selesai} ({(selesai/total*100):.0f}%)", body_style))
        story.append(Paragraph(f"<b>Dalam Proses:</b> {proses}", body_style))
        story.append(Paragraph(f"<b>Tingkat Respons:</b> 87%", body_style))
        story.append(Paragraph(f"<b>Rating Warga:</b> 4.8 / 5.0", body_style))
        story.append(Spacer(1, 10))

        cats = db.execute("SELECT category, COUNT(*) as cnt FROM aspirasi GROUP BY category ORDER BY cnt DESC").fetchall()
        story.append(Paragraph("Berdasarkan Kategori:", heading_style))
        for c in cats:
            story.append(Paragraph(f"• {c['category']}: {c['cnt']} aspirasi", body_style))

    elif report_type == 'infografis':
        story.append(Paragraph("INFOGRAFIS KINERJA BULANAN", title_style))
        story.append(Paragraph(f"Rina Susanti, S.H. — Dapil 3", body_style))
        story.append(Paragraph(f"Periode: {datetime.now().strftime('%B %Y')}", body_style))
        story.append(Spacer(1, 16))

        total = db.execute("SELECT COUNT(*) FROM aspirasi").fetchone()[0]
        selesai = db.execute("SELECT COUNT(*) FROM aspirasi WHERE status='selesai'").fetchone()[0]
        bulan_ini = db.execute("SELECT COUNT(*) FROM aspirasi WHERE created_at >= ?", 
                               ((datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),)).fetchone()[0]

        metrics = [
            ("Total Aspirasi Masuk", str(total)),
            ("Selesai", str(selesai)),
            ("Bulan Ini", str(bulan_ini)),
            ("Tingkat Respons", "87%"),
            ("Rating Warga", "⭐ 4.8 / 5.0"),
            ("Kelurahan Terjangkau", "67"),
        ]
        for label, value in metrics:
            story.append(Paragraph(f"<b>{label}:</b> {value}", body_style))
            story.append(Spacer(1, 4))

    db.close()
    doc.build(story)
    buf.seek(0)
    return buf

@app.route('/api/report/<report_type>')
def api_report(report_type):
    if report_type not in ('reses', 'kinerja', 'infografis'):
        return jsonify({'error': 'Invalid report type'}), 400
    try:
        buf = create_report_pdf(report_type)
        return send_file(buf, mimetype='application/pdf', as_attachment=True,
                        download_name=f'laporan-{report_type}-{datetime.now().strftime("%Y%m%d")}.pdf')
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================
# SERVE STATIC
# ============================================================

@app.route('/')
def serve_dewan():
    return app.send_static_file('index.html')

@app.route('/warga')
def serve_warga():
    return app.send_static_file('warga.html')

@app.route('/<path:path>')
def serve_static(path):
    if os.path.exists(os.path.join(app.static_folder, path)):
        return app.send_static_file(path)
    return jsonify({'error': 'Not found'}), 404

# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5050))
    init_db()
    seed_data()
    print("\n" + "="*60)
    print("  DewanConnect Backend Server")
    print("  Dewan Dashboard : http://localhost:" + str(port))
    print("  Warga View      : http://localhost:" + str(port) + "/warga")
    print("  API Base        : http://localhost:" + str(port) + "/api")
    print("="*60 + "\n")
    app.run(host='0.0.0.0', port=port, debug=False)
