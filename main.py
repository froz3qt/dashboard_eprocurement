import os
import json
import hashlib
from datetime import timedelta
import pymysql
from flask import Flask, render_template, request, session, redirect, url_for, flash

pymysql.install_as_MySQLdb()
import MySQLdb

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'template'),
    static_folder=os.path.join(BASE_DIR, 'static')
)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'supersecretkey_ahp_vendor')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=5)

@app.before_request
def cek_session_timeout():
    session.permanent = True

def get_db():
    return MySQLdb.connect(
        host=os.environ.get('MYSQL_HOST', 'localhost'),
        port=int(os.environ.get('MYSQL_PORT', 3306)),
        user=os.environ.get('MYSQL_USER', 'root'),
        password=os.environ.get('MYSQL_PASSWORD', ''),
        database=os.environ.get('MYSQL_DB', 'db_vendor_ahp')
    )

KRITERIA_STANDAR = [
    {
        "kode": "C1",
        "nama": "Komitmen",
        "subkriteria": [
            {"kode": "C1.1", "nama": "Ketepatan waktu pengiriman/penyelesaian pekerjaan"},
            {"kode": "C1.2", "nama": "Kemampuan menyelesaikan pekerjaan sesuai TOR/Kontrak/PO"},
            {"kode": "C1.3", "nama": "Tanggung jawab terhadap keterlambatan/ketidaksesuaian"}
        ]
    },
    {
        "kode": "C2",
        "nama": "Kompetensi",
        "subkriteria": [
            {"kode": "C2.1", "nama": "Keahlian teknis sesuai jenis barang/jasa"},
            {"kode": "C2.2", "nama": "Pemahaman terhadap spesifikasi teknis"},
            {"kode": "C2.3", "nama": "Kompetensi dan sertifikasi tenaga kerja"}
        ]
    },
    {
        "kode": "C3",
        "nama": "Komunikasi",
        "subkriteria": [
            {"kode": "C3.1", "nama": "Kecepatan respons terhadap pertanyaan/permintaan informasi"},
            {"kode": "C3.2", "nama": "Kemudahan komunikasi melalui berbagai saluran"},
            {"kode": "C3.3", "nama": "Kemampuan menjelaskan solusi/tindakan korektif"}
        ]
    },
    {
        "kode": "C4",
        "nama": "Kepatuhan",
        "subkriteria": [
            {"kode": "C4.1", "nama": "Kepatuhan terhadap ketentuan kontrak/perjanjian"},
            {"kode": "C4.2", "nama": "Kepatuhan terhadap standar keselamatan dan kesehatan kerja"},
            {"kode": "C4.3", "nama": "Konsistensi menyerahkan dokumen pendukung"}
        ]
    },
    {
        "kode": "C5",
        "nama": "Harga",
        "subkriteria": [
            {"kode": "C5.1", "nama": "Kewajaran harga terhadap kualitas barang/jasa"},
            {"kode": "C5.2", "nama": "Perbandingan total pengadaan dengan manfaat/nilai"},
            {"kode": "C5.3", "nama": "Kemampuan melakukan negosiasi harga"}
        ]
    }
]

RI_DICT = {1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}

def hitung_matriks_ahp(n, prefix, form_data, saaty_inputs):
    # Inisialisasi matriks n x n bernilai 1.0 (Python murni tanpa numpy)
    matrix = [[1.0 for _ in range(n)] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            key = f'{prefix}_{i}_{j}'
            val = float(form_data.get(key, 1.0))
            saaty_inputs[key] = val
            matrix[i][j] = val
            matrix[j][i] = 1.0 / val

    # Jumlah tiap kolom
    col_sums = [sum(matrix[i][j] for i in range(n)) for j in range(n)]

    # Normalisasi matriks & hitung bobot prioritas (rata-rata baris)
    norm_matrix = [[matrix[i][j] / col_sums[j] for j in range(n)] for i in range(n)]
    weights = [sum(norm_matrix[i]) / n for i in range(n)]

    # Hitung Lambda Max, CI, dan CR
    weighted_sum = [sum(matrix[i][j] * weights[j] for j in range(n)) for i in range(n)]
    lambda_max = sum(weighted_sum[i] / weights[i] for i in range(n)) / n
    ci = (lambda_max - n) / (n - 1) if n > 1 else 0.0
    ri = RI_DICT.get(n, 1.12)
    cr = (ci / ri) if ri > 0 else 0.0

    return weights, round(float(cr), 4), matrix

def hitung_ahp_2_level(form_data):
    saaty_inputs = {}
    w_kriteria, cr_utama, matrix_utama = hitung_matriks_ahp(5, 'saaty_k', form_data, saaty_inputs)
    status_konsistensi = "Konsisten (CR <= 0.1)" if cr_utama <= 0.1 else "Tidak Konsisten (CR > 0.1)"

    hasil_hierarki = []
    sub_matrices = {}
    all_sub_global = []

    for idx, k in enumerate(KRITERIA_STANDAR):
        bobot_k = float(w_kriteria[idx])
        w_sub, cr_sub, matrix_sub = hitung_matriks_ahp(3, f'saaty_s{idx}', form_data, saaty_inputs)
        sub_matrices[k["kode"]] = {
            "matrix": matrix_sub,
            "cr": cr_sub,
            "konsisten": cr_sub <= 0.1
        }

        sub_items = []
        for s_idx, sub in enumerate(k["subkriteria"]):
            bobot_lokal = float(w_sub[s_idx])
            bobot_global = bobot_k * bobot_lokal
            sub_dict = {
                "kode": sub["kode"],
                "nama": sub["nama"],
                "kriteria_kode": k["kode"],
                "kriteria_nama": k["nama"],
                "bobot_lokal": round(bobot_lokal, 4),
                "persen_lokal": round(bobot_lokal * 100),
                "bobot_global": round(bobot_global, 4),
                "persen_global": round(bobot_global * 100)
            }
            sub_items.append(sub_dict)
            all_sub_global.append(sub_dict)

        hasil_hierarki.append({
            "kode": k["kode"],
            "nama": k["nama"],
            "bobot_kriteria": round(bobot_k, 4),
            "persen_kriteria": round(bobot_k * 100, 2),
            "cr_sub": cr_sub,
            "subkriteria": sub_items
        })

    ranking_subkriteria = sorted(all_sub_global, key=lambda x: x["bobot_global"], reverse=True)

    payload_bobot = {
        "hierarki": hasil_hierarki,
        "ranking_subkriteria": ranking_subkriteria
    }
    payload_matriks = {
        "utama": matrix_utama,
        "sub": sub_matrices
    }

    return cr_utama, status_konsistensi, payload_matriks, payload_bobot, saaty_inputs

# ========================================================
# 1. AUTENTIKASI
# ========================================================

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = hashlib.md5(password.encode()).hexdigest()

        db = get_db()
        cur = db.cursor()
        cur.execute("""
            SELECT u.id_user, u.id_employee, u.id_role, u.username, e.employee_name 
            FROM user u 
            INNER JOIN employee e ON u.id_employee = e.id_employee 
            WHERE u.username = %s AND (u.password = %s OR u.password = %s)
        """, (username, hashed_password, password))
        user_data = cur.fetchone()
        cur.close()
        db.close()

        if user_data:
            session['id_user'] = user_data[0]
            session['id_employee'] = user_data[1]
            session['id_role'] = user_data[2]  # 101: Admin, 102: Staf Procurement, 103: Customer
            session['username'] = user_data[3]
            session['employee_name'] = user_data[4]
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau Password salah!', 'danger')

    return render_template('login.html')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        username = request.form['username'].strip()
        employee_name = request.form['employee_name'].strip()
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        if new_password != confirm_password:
            flash('Konfirmasi password baru tidak sesuai!', 'danger')
            return redirect(url_for('forgot_password'))

        db = get_db()
        cur = db.cursor()
        cur.execute("""
            SELECT u.id_user 
            FROM user u
            INNER JOIN employee e ON u.id_employee = e.id_employee
            WHERE u.username = %s AND LOWER(e.employee_name) = LOWER(%s)
        """, (username, employee_name))
        user_found = cur.fetchone()

        if not user_found:
            cur.close()
            db.close()
            flash('Username dan Nama Lengkap tidak cocok atau tidak ditemukan!', 'danger')
            return redirect(url_for('forgot_password'))

        hashed_pw = hashlib.md5(new_password.encode()).hexdigest()
        cur.execute("UPDATE user SET password = %s WHERE id_user = %s", (hashed_pw, user_found[0]))
        db.commit()
        cur.close()
        db.close()

        flash('Password berhasil diperbarui! Silakan login dengan password baru.', 'success')
        return redirect(url_for('login'))

    return render_template('forgot_password.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/logout-timeout')
def logout_timeout():
    session.clear()
    flash('Anda telah logout karena tidak ada aktivitas, silahkan login kembali', 'warning')
    return redirect(url_for('login'))

# ========================================================
# 2. DASHBOARD UTAMA (SEMUA USER: REAL-TIME PR & WORKFLOW)
# ========================================================

@app.route("/dashboard")
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT COUNT(*) FROM purchase_requisition")
    total_pr = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM purchase_requisition WHERE status = 'Diterima'")
    total_pr_diterima = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM purchase_requisition WHERE status = 'Menunggu Verifikasi'")
    total_pr_pending = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM purchase_requisition WHERE status = 'Perlu Revisi'")
    total_pr_revisi = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM purchase_requisition WHERE consistency_ratio IS NOT NULL AND consistency_ratio <= 0.1")
    total_konsisten = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM purchase_requisition WHERE consistency_ratio IS NOT NULL AND consistency_ratio > 0.1")
    total_tidak_konsisten = cur.fetchone()[0]

    if session.get('id_role') == 103:
        cur.execute("""
            SELECT pr.id_pr, pr.judul_pengadaan, pr.unit_pemohon, pr.tanggal_pr, 
                   pr.consistency_ratio, pr.status_konsistensi, pr.status, e.employee_name
            FROM purchase_requisition pr
            INNER JOIN user u ON pr.id_user_customer = u.id_user
            INNER JOIN employee e ON u.id_employee = e.id_employee
            WHERE pr.id_user_customer = %s
            ORDER BY pr.id_pr DESC
            LIMIT 6
        """, (session['id_user'],))
    else:
        cur.execute("""
            SELECT pr.id_pr, pr.judul_pengadaan, pr.unit_pemohon, pr.tanggal_pr, 
                   pr.consistency_ratio, pr.status_konsistensi, pr.status, e.employee_name
            FROM purchase_requisition pr
            INNER JOIN user u ON pr.id_user_customer = u.id_user
            INNER JOIN employee e ON u.id_employee = e.id_employee
            ORDER BY pr.id_pr DESC
            LIMIT 6
        """)
    recent_prs = cur.fetchall()

    cur.close()
    db.close()

    return render_template(
        'dashboard.html',
        total_pr=total_pr,
        total_pr_diterima=total_pr_diterima,
        total_pr_pending=total_pr_pending,
        total_pr_revisi=total_pr_revisi,
        total_konsisten=total_konsisten,
        total_tidak_konsisten=total_tidak_konsisten,
        recent_prs=recent_prs
    )

# ========================================================
# 3. HAK AKSES ADMIN (101): KELOLA AKUN & PERAN PENGGUNA
# ========================================================

@app.route('/admin/manage-users')
def manage_users():
    if 'username' not in session or session.get('id_role') != 101:
        flash('Akses ditolak! Halaman ini khusus Admin.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT u.id_user, u.username, e.employee_name, r.role_name, u.id_role, u.id_employee
        FROM user u
        INNER JOIN employee e ON u.id_employee = e.id_employee
        INNER JOIN role r ON u.id_role = r.id_role
        ORDER BY u.id_user ASC
    """)
    users = cur.fetchall()

    cur.execute("SELECT id_role, role_name FROM role")
    roles = cur.fetchall()
    cur.close()
    db.close()

    return render_template('manage_users.html', users=users, roles=roles)

@app.route('/admin/manage-users/add', methods=['POST'])
def add_user():
    if 'username' not in session or session.get('id_role') != 101:
        return redirect(url_for('login'))

    employee_name = request.form['employee_name']
    username = request.form['username']
    password = hashlib.md5(request.form['password'].encode()).hexdigest()
    id_role = request.form['id_role']

    db = get_db()
    cur = db.cursor()
    try:
        cur.execute("INSERT INTO employee (employee_name) VALUES (%s)", (employee_name,))
        id_employee = cur.lastrowid
        cur.execute("INSERT INTO user (id_employee, id_role, username, password) VALUES (%s, %s, %s, %s)",
                    (id_employee, id_role, username, password))
        db.commit()
        flash('Akun pengguna baru berhasil ditambahkan!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Gagal menambahkan akun: {str(e)}', 'danger')
    finally:
        cur.close()
        db.close()

    return redirect(url_for('manage_users'))

@app.route('/admin/manage-users/update-role', methods=['POST'])
def update_user_role():
    if 'username' not in session or session.get('id_role') != 101:
        return redirect(url_for('login'))

    id_user = request.form['id_user']
    id_role = request.form['id_role']

    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE user SET id_role = %s WHERE id_user = %s", (id_role, id_user))
    db.commit()
    cur.close()
    db.close()

    flash('Peran (Role) pengguna berhasil diperbarui!', 'success')
    return redirect(url_for('manage_users'))

@app.route('/admin/manage-users/delete/<int:id_user>')
def delete_user(id_user):
    if 'username' not in session or session.get('id_role') != 101:
        return redirect(url_for('login'))

    if id_user == session.get('id_user'):
        flash('Tidak dapat menonaktifkan/menghapus akun Anda sendiri yang sedang login!', 'danger')
        return redirect(url_for('manage_users'))

    db = get_db()
    cur = db.cursor()
    try:
        cur.execute("DELETE FROM user WHERE id_user = %s", (id_user,))
        db.commit()
        flash('Akun pengguna berhasil dinonaktifkan/dihapus!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Gagal menghapus akun: {str(e)}', 'danger')
    finally:
        cur.close()
        db.close()

    return redirect(url_for('manage_users'))

# ========================================================
# 4. HAK AKSES CUSTOMER (103): BUAT PR (2 HALAMAN) & REVISI
# ========================================================

@app.route("/customer/buat-pr", methods=['GET', 'POST'])
def buat_pr():
    if 'username' not in session or session.get('id_role') != 103:
        flash('Akses ditolak! Halaman ini khusus Customer.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        session['draft_pr'] = {
            'judul_pengadaan': request.form['judul_pengadaan'],
            'unit_pemohon': request.form['unit_pemohon'],
            'kategori_pengadaan': request.form['kategori_pengadaan'],
            'jumlah_kuantitas': int(request.form['jumlah_kuantitas']),
            'satuan': request.form['satuan'],
            'estimasi_anggaran': float(request.form['estimasi_anggaran']),
            'tanggal_pr': request.form['tanggal_pr'],
            'tanggal_dibutuhkan': request.form['tanggal_dibutuhkan'],
            'deskripsi_kebutuhan': request.form['deskripsi_kebutuhan']
        }
        return redirect(url_for('buat_pr_saaty'))

    draft = session.get('draft_pr', {})
    return render_template('customer_buat_pr.html', draft=draft)

@app.route("/customer/buat-pr/saaty", methods=['GET', 'POST'])
def buat_pr_saaty():
    if 'username' not in session or session.get('id_role') != 103:
        flash('Akses ditolak! Halaman ini khusus Customer.', 'danger')
        return redirect(url_for('dashboard'))

    if 'draft_pr' not in session:
        flash('Silakan lengkapi detail pengajuan PR pada Halaman 1 terlebih dahulu.', 'warning')
        return redirect(url_for('buat_pr'))

    draft = session['draft_pr']

    if request.method == 'POST':
        cr, status_konsistensi, payload_matriks, payload_bobot, saaty_inputs = hitung_ahp_2_level(request.form)

        db = get_db()
        cur = db.cursor()
        cur.execute("""
            INSERT INTO purchase_requisition 
            (id_user_customer, judul_pengadaan, unit_pemohon, kategori_pengadaan, jumlah_kuantitas, satuan, 
             estimasi_anggaran, deskripsi_kebutuhan, tanggal_pr, tanggal_dibutuhkan, status, 
             consistency_ratio, status_konsistensi, matriks_json, bobot_kriteria_json, saaty_input_json) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Menunggu Verifikasi', %s, %s, %s, %s, %s)
        """, (
            session['id_user'], draft['judul_pengadaan'], draft['unit_pemohon'], draft['kategori_pengadaan'],
            draft['jumlah_kuantitas'], draft['satuan'], draft['estimasi_anggaran'], draft['deskripsi_kebutuhan'],
            draft['tanggal_pr'], draft['tanggal_dibutuhkan'], cr, status_konsistensi,
            json.dumps(payload_matriks), json.dumps(payload_bobot), json.dumps(saaty_inputs)
        ))
        db.commit()
        cur.close()
        db.close()

        session.pop('draft_pr', None)
        flash('Purchase Requisition (PR) beserta Pembobotan Kriteria & Subkriteria Saaty berhasil dikirim!', 'success')
        return redirect(url_for('customer_my_pr'))

    return render_template('customer_buat_pr_saaty.html', draft=draft, kriteria_list=KRITERIA_STANDAR)

@app.route("/customer/my-pr")
def customer_my_pr():
    if 'username' not in session or session.get('id_role') != 103:
        flash('Akses ditolak! Halaman ini khusus Customer.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT id_pr, judul_pengadaan, unit_pemohon, kategori_pengadaan, jumlah_kuantitas, satuan, 
               estimasi_anggaran, deskripsi_kebutuhan, tanggal_pr, tanggal_dibutuhkan, status, 
               catatan_procurement, consistency_ratio, status_konsistensi
        FROM purchase_requisition 
        WHERE id_user_customer = %s
        ORDER BY id_pr DESC
    """, (session['id_user'],))
    pr_data = cur.fetchall()
    cur.close()
    db.close()

    return render_template('customer_pr.html', pr_data=pr_data)

@app.route("/customer/edit-pr/<int:id_pr>", methods=['GET', 'POST'])
def edit_pr(id_pr):
    if 'username' not in session or session.get('id_role') != 103:
        flash('Akses ditolak! Halaman ini khusus Customer.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()

    if request.method == 'POST':
        judul = request.form['judul_pengadaan']
        unit = request.form['unit_pemohon']
        kategori = request.form['kategori_pengadaan']
        kuantitas = int(request.form['jumlah_kuantitas'])
        satuan = request.form['satuan']
        anggaran = float(request.form['estimasi_anggaran'])
        tanggal_pr = request.form['tanggal_pr']
        tanggal_dibutuhkan = request.form['tanggal_dibutuhkan']
        deskripsi = request.form['deskripsi_kebutuhan']

        cr, status_konsistensi, payload_matriks, payload_bobot, saaty_inputs = hitung_ahp_2_level(request.form)

        cur.execute("""
            UPDATE purchase_requisition 
            SET judul_pengadaan = %s, unit_pemohon = %s, kategori_pengadaan = %s, 
                jumlah_kuantitas = %s, satuan = %s, estimasi_anggaran = %s, 
                deskripsi_kebutuhan = %s, tanggal_pr = %s, tanggal_dibutuhkan = %s, 
                status = 'Menunggu Verifikasi', consistency_ratio = %s, status_konsistensi = %s,
                matriks_json = %s, bobot_kriteria_json = %s, saaty_input_json = %s
            WHERE id_pr = %s AND id_user_customer = %s
        """, (
            judul, unit, kategori, kuantitas, satuan, anggaran, deskripsi, tanggal_pr, tanggal_dibutuhkan,
            cr, status_konsistensi, json.dumps(payload_matriks), json.dumps(payload_bobot), json.dumps(saaty_inputs),
            id_pr, session['id_user']
        ))
        db.commit()
        cur.close()
        db.close()

        flash('Revisi Purchase Requisition & Skala Saaty berhasil dikirim ulang untuk diverifikasi!', 'success')
        return redirect(url_for('customer_my_pr'))

    cur.execute("""
        SELECT id_pr, judul_pengadaan, unit_pemohon, kategori_pengadaan, jumlah_kuantitas, satuan, 
               estimasi_anggaran, deskripsi_kebutuhan, tanggal_pr, tanggal_dibutuhkan, status, 
               catatan_procurement, saaty_input_json
        FROM purchase_requisition 
        WHERE id_pr = %s AND id_user_customer = %s
    """, (id_pr, session['id_user']))
    pr = cur.fetchone()
    cur.close()
    db.close()

    if not pr:
        flash('Data PR tidak ditemukan!', 'danger')
        return redirect(url_for('customer_my_pr'))

    saaty_saved = json.loads(pr[12]) if pr[12] else {}
    return render_template('customer_edit_pr.html', pr=pr, kriteria_list=KRITERIA_STANDAR, saaty_saved=saaty_saved)

# ========================================================
# 5. HAK AKSES STAF PROCUREMENT (102) & ADMIN (101)
# ========================================================

@app.route("/staff/verifikasi-pr")
def staff_verifikasi_pr():
    if 'username' not in session or session.get('id_role') != 102:
        flash('Akses ditolak! Halaman ini khusus Staf Procurement.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT pr.id_pr, e.employee_name, pr.judul_pengadaan, pr.unit_pemohon, pr.kategori_pengadaan, 
               pr.jumlah_kuantitas, pr.satuan, pr.estimasi_anggaran, pr.deskripsi_kebutuhan, 
               pr.tanggal_pr, pr.tanggal_dibutuhkan, pr.status, pr.catatan_procurement,
               pr.consistency_ratio, pr.status_konsistensi, pr.bobot_kriteria_json
        FROM purchase_requisition pr
        INNER JOIN user u ON pr.id_user_customer = u.id_user
        INNER JOIN employee e ON u.id_employee = e.id_employee
        ORDER BY pr.id_pr DESC
    """)
    rows = cur.fetchall()
    cur.close()
    db.close()

    pr_list = []
    for r in rows:
        item = list(r)
        parsed = json.loads(r[15]) if r[15] else {}
        item[15] = parsed.get('hierarki', []) if isinstance(parsed, dict) else parsed
        pr_list.append(item)

    return render_template('daftar_pr.html', pr_data=pr_list)

@app.route("/staff/verifikasi-pr/proses", methods=['POST'])
def proses_verifikasi_pr():
    if 'username' not in session or session.get('id_role') != 102:
        return redirect(url_for('login'))

    id_pr = request.form['id_pr']
    aksi = request.form['aksi']
    catatan = request.form.get('catatan_procurement', '').strip()

    db = get_db()
    cur = db.cursor()

    if aksi == 'diterima':
        cur.execute("""
            UPDATE purchase_requisition 
            SET status = 'Diterima', catatan_procurement = %s 
            WHERE id_pr = %s
        """, (catatan if catatan else 'Dokumen PR & pembobotan kriteria disetujui untuk proses open tender.', id_pr))
        db.commit()
        cur.close()
        db.close()

        flash(f'PR #{id_pr} Diterima! Berikut Ringkasan Hasil AHP (Kriteria & Subkriteria) dari Customer.', 'success')
        return redirect(url_for('hasil_ahp_pr', id_pr=id_pr))

    elif aksi == 'revisi':
        cur.execute("""
            UPDATE purchase_requisition 
            SET status = 'Perlu Revisi', catatan_procurement = %s 
            WHERE id_pr = %s
        """, (catatan, id_pr))
        db.commit()
        cur.close()
        db.close()

        flash(f'PR #{id_pr} dikembalikan ke Customer dengan status Perlu Revisi.', 'warning')
        return redirect(url_for('staff_verifikasi_pr'))

    elif aksi == 'ditolak':
        cur.execute("""
            UPDATE purchase_requisition 
            SET status = 'Ditolak', catatan_procurement = %s 
            WHERE id_pr = %s
        """, (catatan, id_pr))
        db.commit()
        cur.close()
        db.close()

        flash(f'PR #{id_pr} telah Ditolak.', 'danger')
        return redirect(url_for('staff_verifikasi_pr'))

@app.route("/staff/hasil-ahp/<int:id_pr>")
def hasil_ahp_pr(id_pr):
    if 'username' not in session or session.get('id_role') not in [101, 102]:
        flash('Akses ditolak! Khusus Staf Procurement dan Admin.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT pr.id_pr, pr.judul_pengadaan, pr.unit_pemohon, pr.kategori_pengadaan, pr.jumlah_kuantitas,
               pr.satuan, pr.estimasi_anggaran, pr.tanggal_pr, pr.tanggal_dibutuhkan, pr.status,
               pr.consistency_ratio, pr.status_konsistensi, pr.matriks_json, pr.bobot_kriteria_json, 
               e.employee_name, pr.deskripsi_kebutuhan, pr.catatan_procurement
        FROM purchase_requisition pr
        INNER JOIN user u ON pr.id_user_customer = u.id_user
        INNER JOIN employee e ON u.id_employee = e.id_employee
        WHERE pr.id_pr = %s
    """, (id_pr,))
    pr = cur.fetchone()
    cur.close()
    db.close()

    if not pr:
        flash('Data PR tidak ditemukan!', 'danger')
        return redirect(url_for('histori_ahp'))

    matriks_data = json.loads(pr[12]) if pr[12] else {}
    bobot_data = json.loads(pr[13]) if pr[13] else {}

    matrix_utama = matriks_data.get('utama', []) if isinstance(matriks_data, dict) else matriks_data
    sub_matrices = matriks_data.get('sub', {}) if isinstance(matriks_data, dict) else {}
    hierarki = bobot_data.get('hierarki', []) if isinstance(bobot_data, dict) else []
    ranking_subkriteria = bobot_data.get('ranking_subkriteria', []) if isinstance(bobot_data, dict) else []

    return render_template(
        'hasil_ahp.html',
        pr=pr,
        matrix_utama=matrix_utama,
        sub_matrices=sub_matrices,
        hierarki=hierarki,
        ranking_subkriteria=ranking_subkriteria,
        kriteria_standar=KRITERIA_STANDAR
    )

@app.route("/ahp/histori")
def histori_ahp():
    if 'username' not in session or session.get('id_role') not in [101, 102]:
        flash('Akses ditolak! Khusus Staf Procurement dan Admin.', 'danger')
        return redirect(url_for('dashboard'))

    db = get_db()
    cur = db.cursor()
    if session.get('id_role') == 101:
        cur.execute("""
            SELECT pr.id_pr, pr.judul_pengadaan, pr.unit_pemohon, pr.consistency_ratio, pr.status_konsistensi, 
                   pr.tanggal_pr, e.employee_name, pr.status, pr.estimasi_anggaran, pr.catatan_procurement
            FROM purchase_requisition pr
            INNER JOIN user u ON pr.id_user_customer = u.id_user
            INNER JOIN employee e ON u.id_employee = e.id_employee
            WHERE pr.status != 'Menunggu Verifikasi'
            ORDER BY pr.id_pr DESC
        """)
    else:
        cur.execute("""
            SELECT pr.id_pr, pr.judul_pengadaan, pr.unit_pemohon, pr.consistency_ratio, pr.status_konsistensi, 
                   pr.tanggal_pr, e.employee_name, pr.status, pr.estimasi_anggaran, pr.catatan_procurement
            FROM purchase_requisition pr
            INNER JOIN user u ON pr.id_user_customer = u.id_user
            INNER JOIN employee e ON u.id_employee = e.id_employee
            WHERE pr.bobot_kriteria_json IS NOT NULL
            ORDER BY pr.id_pr DESC
        """)
    history_list = cur.fetchall()
    cur.close()
    db.close()

    return render_template('histori_ahp.html', history_list=history_list)

if __name__ == '__main__':
    app.run(debug=True, port=5000)