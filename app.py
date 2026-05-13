from flask import Flask, render_template, request, redirect, url_for, send_from_directory, jsonify, send_file
import os
import json
import io
import yt_dlp
import re
# EKSİK OLAN PARÇALAR EKLENDİ (Artık hata vermez)
from mutagen.mp3 import MP3 
from mutagen.id3 import ID3, APIC
from mutagen.easyid3 import EasyID3

app = Flask(__name__)
UPLOAD_FOLDER = 'static'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Klasör yoksa oluştur
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# --- YARDIMCI FONKSİYONLAR ---
def veri_yukle(dosya_adi):
    if os.path.exists(dosya_adi):
        with open(dosya_adi, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def veri_kaydet(dosya_adi, veri):
    with open(dosya_adi, 'w', encoding='utf-8') as f:
        json.dump(veri, f, ensure_ascii=False)

def sanatci_bul(dosya_adi):
    try:
        ad_govdesi = os.path.splitext(dosya_adi)[0]
        if " - " in ad_govdesi:
            return ad_govdesi.split(" - ")[0].strip()
    except:
        pass
    return "Baby Music"

app.jinja_env.globals.update(sanatci_bul=sanatci_bul)

# --- ANA SAYFA ---
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        youtube_links = request.form.get('youtube_link')
        kategori_form = request.form.get('kategori_secim')
        
        if youtube_links and youtube_links.strip():
            linkler = youtube_links.strip().splitlines()
            
            # Ayarlar
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join(app.config['UPLOAD_FOLDER'], '%(title)s.%(ext)s'),
                'nocheckcertificate': True,
                'ignoreerrors': True,
                'quiet': True,
                'no_warnings': True,
                'writethumbnail': True, # Kapakları indir
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                }
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                for link in linkler:
                    if not link or not link.strip(): continue
                    try:
                        info = ydl.extract_info(link, download=True)
                        if info:
                            # 1. Dosya Adını Temizle
                            orijinal_yol = ydl.prepare_filename(info)
                            orijinal_ad = os.path.basename(orijinal_yol)
                            ad_kismi, uzanti = os.path.splitext(orijinal_ad)
                            
                            temiz_ad = re.sub(r'\s*[\(\[](official\s*(audio|video|clip|music video)|video|clip|lyrics|lyric video|hq|hd)[\)\]]', '', ad_kismi, flags=re.IGNORECASE)
                            temiz_ad = re.sub(r'\s*-\s*', ' - ', temiz_ad)
                            temiz_ad = re.sub(r'\s+', ' ', temiz_ad).strip()
                            
                            # 2. Dosyayı .mp3 Yap (Kandırmaca ama çalışır)
                            # İnen dosya .webm olsa bile adını .mp3 yapıyoruz
                            yeni_ad = temiz_ad + ".mp3"
                            yeni_yol = os.path.join(app.config['UPLOAD_FOLDER'], yeni_ad)
                            
                            if os.path.exists(orijinal_yol):
                                # Çakışma varsa sayı ekle
                                sayac = 1
                                while os.path.exists(yeni_yol):
                                    yeni_ad = f"{temiz_ad} ({sayac}).mp3"
                                    yeni_yol = os.path.join(app.config['UPLOAD_FOLDER'], yeni_ad)
                                    sayac += 1
                                
                                try:
                                    os.rename(orijinal_yol, yeni_yol)
                                except: pass

                            # 3. Kapağı da Düzenle (webp -> jpg/png gibi davran)
                            for ext in ['.webp', '.jpg', '.png']:
                                eski_resim = os.path.join(app.config['UPLOAD_FOLDER'], ad_kismi + ext)
                                if os.path.exists(eski_resim):
                                    yeni_resim = os.path.join(app.config['UPLOAD_FOLDER'], os.path.splitext(yeni_ad)[0] + ext)
                                    try: os.rename(eski_resim, yeni_resim)
                                    except: pass

                            # 4. Kategori Kaydet
                            secilen_kat = "Karışık"
                            if kategori_form and kategori_form != "Otomatik":
                                secilen_kat = kategori_form
                            else:
                                b = temiz_ad.lower()
                                if any(x in b for x in ['ceza', 'sagopa', 'gazapizm', 'uzi', 'cakal', 'reckol', 'blok3', 'lvbel', 'motive', 'ati242', 'organize', 'batuflex', 'drill', 'trap', 'hiphop', 'rap']):
                                    secilen_kat = "Rap"
                                elif any(x in b for x in ['müslüm', 'ferdi', 'orhan', 'azer', 'cengiz', 'hakan taşıyan', 'kibariye', 'bergen', 'damar', 'arabesk', 'türkü']):
                                    secilen_kat = "Arabesk"
                                elif any(x in b for x in ['tarkan', 'hande', 'demet', 'gülşen', 'edis', 'murat boz', 'hadise', 'pop', 'remix']):
                                    secilen_kat = "Pop"

                            kategoriler = veri_yukle('kategoriler.json')
                            kategoriler[yeni_ad] = secilen_kat
                            veri_kaydet('kategoriler.json', kategoriler)
                            
                    except Exception as e:
                        print(f"Hata: {e}")
                
        return redirect(url_for('index'))

    # Listele (webm, mp3 hepsini görsün)
    sarkilar = [f for f in os.listdir(UPLOAD_FOLDER) if f.lower().endswith(('.mp3', '.m4a', '.wav', '.ogg', '.webm', '.opus'))]
    favoriler = veri_yukle('favoriler.json')
    gecmis = veri_yukle('gecmis.json')
    sayac = veri_yukle('sayac.json')
    kategoriler = veri_yukle('kategoriler.json')
    
    return render_template('index.html', sarki_listesi=sarkilar, favoriler=favoriler, gecmis=gecmis, sayac=sayac, kategoriler=kategoriler)

# --- KAPAK GETİRME (Hatasız) ---
@app.route('/kapak_getir/<sarki_adi>')
def kapak_getir(sarki_adi):
    base = os.path.splitext(sarki_adi)[0]
    # Yanındaki resim dosyasına bak
    for ext in ['.webp', '.jpg', '.png', '.jpeg']:
        if os.path.exists(os.path.join(UPLOAD_FOLDER, base + ext)):
             return send_from_directory(UPLOAD_FOLDER, base + ext)
    
    # MP3 içine bak (Buradaki hatayı düzelttik)
    try:
        if sarki_adi.lower().endswith(('.mp3', '.m4a')):
            mp3_path = os.path.join(UPLOAD_FOLDER, sarki_adi)
            audio = MP3(mp3_path, ID3=ID3)
            for tag in audio.tags.values():
                if isinstance(tag, APIC):
                    return send_file(io.BytesIO(tag.data), mimetype=tag.mime)
    except: pass
    
    return "", 404

# --- DİĞERLERİ ---
@app.route('/kapak_yukle', methods=['POST'])
def kapak_yukle():
    if 'resim' not in request.files: return 'Hata', 400
    file = request.files['resim']
    sarki_adi = request.form.get('sarki_adi')
    if file and sarki_adi:
        base = os.path.splitext(sarki_adi)[0]
        ext = os.path.splitext(file.filename)[1].lower()
        for e in ['.jpg', '.jpeg', '.png', '.webp']:
            try: os.remove(os.path.join(app.config['UPLOAD_FOLDER'], base + e))
            except: pass
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], base + ext))
    return redirect(url_for('index'))

@app.route('/kategori_degistir', methods=['POST'])
def kategori_degistir():
    v = request.get_json(); k = veri_yukle('kategoriler.json'); k[v.get('sarki')] = v.get('kategori'); veri_kaydet('kategoriler.json', k); return jsonify({'status': 'ok'})

@app.route('/sil/<filename>')
def sil(filename):
    try:
        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        base = os.path.splitext(filename)[0]
        for ext in ['.jpg', '.jpeg', '.png', '.txt', '.webp']:
            try: os.remove(os.path.join(app.config['UPLOAD_FOLDER'], base + ext))
            except: pass
    except: pass
    return redirect(url_for('index'))

@app.route('/favori_degistir', methods=['POST'])
def favori_degistir():
    v = request.get_json(); s = v.get('sarki'); f = veri_yukle('favoriler.json'); d = "cikarildi"
    if s in f: f.remove(s)
    else: f.append(s); d = "eklendi"
    veri_kaydet('favoriler.json', f); return jsonify({'durum': d})

@app.route('/gecmise_ekle', methods=['POST'])
def gecmise_ekle():
    v=request.get_json(); s=v.get('sarki'); g=veri_yukle('gecmis.json')
    if s in g: g.remove(s)
    g.insert(0, s); veri_kaydet('gecmis.json', g[:10]); return jsonify({'status':'ok'})

@app.route('/sayac_arttir', methods=['POST'])
def sayac_arttir():
    v=request.get_json(); s=v.get('sarki'); c=veri_yukle('sayac.json')
    c[s] = c.get(s, 0) + 1; veri_kaydet('sayac.json', c); return jsonify({'yeni_sayi': c[s]})

@app.route('/soz_kaydet', methods=['POST'])
def soz_kaydet():
    v=request.get_json(); b=os.path.splitext(v.get('sarki'))[0]
    with open(os.path.join(app.config['UPLOAD_FOLDER'], b+".txt"), 'w', encoding='utf-8') as f: f.write(v.get('sozler'))
    return jsonify({'status':'ok'})

@app.route('/soz_getir/<sarki_adi>')
def soz_getir(sarki_adi):
    b=os.path.splitext(sarki_adi)[0]; p=os.path.join(app.config['UPLOAD_FOLDER'], b+".txt")
    if os.path.exists(p): 
        with open(p,'r',encoding='utf-8') as f: return jsonify({'sozler':f.read()})
    return jsonify({'sozler': None})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)