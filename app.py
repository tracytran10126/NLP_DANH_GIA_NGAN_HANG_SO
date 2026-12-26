# Dashboard Đề tài 5 - Phân tích đánh giá ứng dụng ngân hàng số theo khía cạnh
# Chạy:  streamlit run app.py
# Màu và chữ:  .streamlit/config.toml  +  mục "Hệ thống thiết kế" bên dưới
# Dữ liệu đọc từ thư mục du_lieu/ đặt cạnh file này:
#   dinh_huong_phat_trien.xlsx  (notebook tao_du_lieu_dinh_huong_phat_trien.ipynb)
#   so_sanh_ngan_hang.xlsx      (notebook tao_du_lieu_so_sanh_ngan_hang.ipynb)
#   theo_doi_phien_ban.xlsx     (notebook theo_doi_phien_ban.ipynb)
#   do_vung_phien_ban.xlsx      (notebook kiem_tra_do_vung_phien_ban.ipynb)
#   ket_qua_qwen3_lora.xlsx     (notebook qwen3_lora_trich_y_kien.ipynb)
#   mo_hinh_nhe.json            (notebook tao_mo_hinh_nhe_cau_moi.ipynb)
#   adapter_tot_nhat/           (tuỳ chọn - để thử câu mới bằng Qwen3)
import json
import math
import re
import unicodedata
from importlib.util import find_spec
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

THU_MUC = Path(__file__).parent / 'du_lieu'
ADAPTER = THU_MUC / 'adapter_tot_nhat'
MO_HINH_GOC = 'Qwen/Qwen3-1.7B'

st.set_page_config(page_title='Đánh giá ứng dụng ngân hàng', page_icon=':material/monitoring:', layout='wide')

# ==================== Hệ thống thiết kế ====================
# Mỗi màu chỉ có một nghĩa, dùng giống nhau ở mọi trang.
CHINH = '#1757ac'      # ngân hàng đang xem
NEN = '#b4bdc9'        # các ngân hàng khác, mức bình thường
XAU = '#dc3c3d'        # yếu hơn, cảnh báo
TOT = '#257de0'        # mạnh hơn
LUU_Y = '#d9660b'      # nên theo dõi
CHU, CHU_PHU, LUOI = '#1b2430', '#5b6675', '#e8ecf1'
THANG_MAU = ['#f3f7fc', '#cce3fd', '#84b9f3', '#338ced', '#1757ac']   # ít -> nhiều

st.html("""<style>
  .block-container {max-width: 1180px; padding-top: 2.6rem;}
  h1 {letter-spacing: -.01em; padding-bottom: .1rem;}
  [data-testid="stMetric"] {background: #fff; min-height: 96px;}
  [data-testid="stMetricLabel"] p {color: #5b6675; font-size: .9rem;}
</style>""")

# Tên hiển thị
TEN_NH = {'acb': 'ACB', 'agribank': 'Agribank', 'mbbank': 'MB', 'techcombank': 'Techcombank', 'vietcombank': 'Vietcombank'}
TEN_KC = {
    'tat_ca': 'Tất cả', 'dangnhap_xacthuc': 'Đăng nhập', 'chuyentien_thanhtoan': 'Chuyển tiền', 'tocdo_error': 'Tốc độ và lỗi app',
    'phi': 'Phí', 'CSKH': 'Chăm sóc khách hàng', 'giao_dien': 'Giao diện', 'other': 'Khác',
}
TEN_KY = {'cung_ky': 'Gần đây (từ 26/08/2026)', 'toan_bo': 'Toàn bộ dữ liệu'}
CAM_XUC = {'tich_cuc': ':green-badge[Tích cực]', 'tieu_cuc': ':red-badge[Tiêu cực]', 'trung_tinh': ':gray-badge[Trung tính]'}


def ten_nh(b):
    return TEN_NH.get(b, b)


def ten_kc(k):
    return TEN_KC.get(k, k)


def so(v, n=1):
    """1234.5 -> '1.234,5'"""
    return f'{v:,.{n}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def pt(v, n=0):
    return so(v, n) + '%'


def ngay(d):
    return f'{pd.Timestamp(d):%d/%m/%Y}'


def ve(fig, cao, key, tieu_de_x='', tieu_de_y='', chu_giai=True):
    """Vẽ biểu đồ theo một kiểu chung."""
    fig.update_layout(
        height=cao, margin=dict(l=8, r=8, t=36 if chu_giai else 12, b=8), separators=',.',
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(family='Be Vietnam Pro, sans-serif', color=CHU, size=13),
        showlegend=chu_giai, legend=dict(orientation='h', x=0, y=1.02, yanchor='bottom', title=''),
        hoverlabel=dict(bgcolor='#fff', bordercolor=LUOI, font=dict(color=CHU)))
    fig.update_xaxes(title=dict(text=tieu_de_x, font=dict(size=12, color=CHU_PHU)), gridcolor=LUOI, zeroline=False, automargin=True, ticklabelstandoff=8)
    fig.update_yaxes(title=dict(text=tieu_de_y, font=dict(size=12, color=CHU_PHU)), gridcolor=LUOI, zeroline=False, automargin=True, ticklabelstandoff=8)
    st.plotly_chart(fig, width='stretch', key=key, theme=None, config={'displayModeBar': False})


def bang(d, cot=None, le=0):
    """Hiện bảng, số viết kiểu Việt Nam (1.234,5)."""
    st.dataframe(d.style.format(decimal=',', thousands='.', precision=le), width='stretch', hide_index=True, column_config=cot)


def dat_nhan(xs, ys, nhan):
    """Chọn vị trí nhãn (trên, dưới, phải, trái) sao cho ít đè lên nhãn và bong bóng khác nhất. Toạ độ tính bằng pixel."""
    diem = list(zip(xs, ys))
    da_dat, ra = [], []
    chong = lambda a, b: max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    for i, ((x, y), t) in enumerate(zip(diem, nhan)):
        w = 7.5 * len(t)
        o = {'top center': (x - w / 2, y + 14, x + w / 2, y + 32), 'bottom center': (x - w / 2, y - 32, x + w / 2, y - 14),
             'middle right': (x + 14, y - 9, x + 14 + w, y + 9), 'middle left': (x - 14 - w, y - 9, x - 14, y + 9)}
        vat = da_dat + [(a - 12, b - 12, a + 12, b + 12) for j, (a, b) in enumerate(diem) if j != i]
        chon = min(o, key=lambda k: sum(chong(o[k], v) for v in vat) + (1000 if o[k][0] < 0 else 0))
        da_dat.append(o[chon])
        ra.append(chon)
    return ra


def dau_trang(tieu_de, mo_ta):
    st.title(tieu_de)
    st.markdown(f':gray[{mo_ta}]')


# ==================== Dữ liệu ====================
def khoa_phien_ban(v):
    """'6.5.10' -> (6, 5, 10) để sắp đúng thứ tự (6.5.10 sau 6.5.9)."""
    return tuple(int(x) for x in re.findall(r'\d+', str(v)))


def che_thong_tin(text):
    """Che thông tin cá nhân trước khi hiển thị (email, số điện thoại, số tài khoản/thẻ)."""
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '[EMAIL]', text)
    text = re.sub(r'(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9,10}(?!\d)', '[SĐT]', text)
    text = re.sub(r'(?<!\d)\d(?:[\s-]?\d){7,18}(?!\d)', '[SỐ TK]', text)
    return text


@st.cache_data(show_spinner='Đang đọc dữ liệu...')
def doc_excel(duong_dan, mtime):
    return pd.read_excel(duong_dan, sheet_name=None)


def doc(ten):
    f = THU_MUC / ten
    return doc_excel(str(f), f.stat().st_mtime) if f.exists() else None


def can(ten, notebook):
    """Đọc file; nếu thiếu thì báo rõ cách lấy và dừng trang."""
    d = doc(ten)
    if d is None:
        st.info(f'Thiếu file `du_lieu/{ten}`. Chạy notebook `{notebook}` rồi chép file kết quả vào thư mục `du_lieu`.')
        st.stop()
    return d


def du_lieu_chinh():
    return can('dinh_huong_phat_trien.xlsx', 'tao_du_lieu_dinh_huong_phat_trien.ipynb')


def lay_binh_luan(khia_canh='tat_ca', tu=None, den=None, tu_khoa=''):
    bl = can('so_sanh_ngan_hang.xlsx', 'tao_du_lieu_so_sanh_ngan_hang.ipynb')['binh_luan']
    bl = bl[bl.bank == nh]
    t = pd.to_datetime(bl.date)
    if tu is not None:
        bl = bl[(t >= pd.Timestamp(tu)) & (t < pd.Timestamp(den))]
    if khia_canh != 'tat_ca':
        bl = bl[bl[f'du_doan_{khia_canh}'] == 1]
    if tu_khoa.strip():
        bl = bl[bl.noi_dung.str.contains(tu_khoa.strip(), case=False, na=False, regex=False)]
    return bl


def bang_binh_luan(bl, cao=420):
    st.dataframe(
        pd.DataFrame({'Ngày': pd.to_datetime(bl.date), 'Sao': bl.rating, 'Nội dung': bl.noi_dung,
                      'Phiên bản': bl.appVersion.fillna('')}),
        width='stretch', height=cao if len(bl) > 10 else 'auto', hide_index=True, row_height=44,
        column_config={'Ngày': st.column_config.DateColumn(format='DD/MM/YYYY', width=95),
                       'Sao': st.column_config.NumberColumn(width=50),
                       'Nội dung': st.column_config.TextColumn(width=760),
                       'Phiên bản': st.column_config.TextColumn(width=80)})


# ==================== Trang 1: Tình hình chung ====================
def trang_tinh_hinh_chung():
    x = du_lieu_chinh()
    tq = x['tong_quan'][x['tong_quan'].ky == ky].copy()
    tq['ti_le'] = tq.so_phan_nan / tq.so_danh_gia * 100
    my = x['manh_yeu'][x['manh_yeu'].ky == ky]
    tt, cb = x['theo_tuan'], x['canh_bao']
    dau_4_tuan = tt.tuan.max() - pd.Timedelta(weeks=3)
    cb4 = cb[cb.tuan >= dau_4_tuan]
    tong_kc = my.groupby('khia_canh').so_phan_nan.sum().sort_values()
    lon_nhat = tong_kc.index[-1]
    dau_bang = my.loc[my.groupby('bank').ti_le.idxmax()].set_index('bank')

    dau_trang('Tình hình chung', 'Khách hàng đang đánh giá 5 ứng dụng ngân hàng thế nào trên Google Play.')

    c = st.columns(4)
    c[0].metric('Số đánh giá', so(tq.so_danh_gia.sum(), 0), border=True)
    c[1].metric('Tỉ lệ phàn nàn', pt(tq.so_phan_nan.sum() / tq.so_danh_gia.sum() * 100), border=True,
                help='Phàn nàn = đánh giá 1–2 sao.')
    c[2].metric('Bị phàn nàn nhiều nhất', ten_kc(lon_nhat), border=True)
    c[3].metric('Cảnh báo 4 tuần cuối', len(cb4), border=True,
                help=f'Tính từ tuần {ngay(dau_4_tuan)}. Xem chi tiết ở trang Cảnh báo.')

    cao, thap = tq.loc[tq.ti_le.idxmax()], tq.loc[tq.ti_le.idxmin()]
    y = [f'**{ten_nh(cao.bank)}** bị phàn nàn nhiều nhất ({pt(cao.ti_le)}), **{ten_nh(thap.bank)}** ít nhất ({pt(thap.ti_le)}).',
         f'**{ten_kc(lon_nhat)}** là vấn đề đứng đầu ở {int((dau_bang.khia_canh == lon_nhat).sum())}/5 ngân hàng.']
    if len(cb):
        m = cb.iloc[0]
        y.append(f'Cảnh báo mới nhất: **{ten_nh(m.bank)}**, {ten_kc(m.khia_canh).lower()}, tuần {ngay(m.tuan)}: '
                 f'{m.so_phan_nan} phàn nàn, gấp {so(m.gap)} lần bình thường.')
    with st.container(border=True):
        st.markdown('**Điểm chính**\n' + '\n'.join(f'- {i}' for i in y))

    st.subheader('Từng ngân hàng')
    b = tq.sort_values('ti_le', ascending=False)
    bang(pd.DataFrame({
        'Ngân hàng': b.bank.map(ten_nh), 'Tỉ lệ phàn nàn': b.ti_le, 'Sao trung bình': b.sao_trung_binh,
        'Vấn đề lớn nhất': [ten_kc(dau_bang.khia_canh[i]) for i in b.bank],
        'Cảnh báo 4 tuần cuối': [int((cb4.bank == i).sum()) for i in b.bank], 'Số đánh giá': b.so_danh_gia,
    }), {'Tỉ lệ phàn nàn': st.column_config.ProgressColumn(format='%.0f%%', min_value=0, max_value=100, color=CHINH)}, le=1)

    c1, c2 = st.columns(2, gap='large')
    with c1:
        st.subheader('Khách phàn nàn về điều gì')
        tl = tong_kc / tq.so_danh_gia.sum() * 100
        fig = go.Figure(go.Bar(y=[ten_kc(k) for k in tl.index], x=tl, orientation='h', marker_color=CHINH, width=.55,
                               text=[pt(v) for v in tl], textposition='outside', customdata=tong_kc, cliponaxis=False,
                               hovertemplate='%{y}: %{customdata:,} phàn nàn<extra></extra>'))
        fig.update_xaxes(range=[0, tl.max() * 1.15])
        ve(fig, 330, 'tc_kc', '% tổng số đánh giá của 5 ngân hàng', chu_giai=False)
    with c2:
        st.subheader('Phàn nàn theo tuần')
        t = tt[tt.khia_canh == 'tat_ca']
        if ky == 'cung_ky':
            t = t[t.tuan >= pd.Timestamp('2026-08-26')]
        t = t[t.so_danh_gia >= 15]
        fig = go.Figure()
        for i, b in enumerate([b for b in TEN_NH if b != nh] + [nh]):
            d = t[t.bank == b]
            fig.add_scatter(x=d.tuan, y=d.ti_le, mode='lines', name=ten_nh(b) if b == nh else 'Ngân hàng khác',
                            legendgroup='nh' if b == nh else 'khac', showlegend=b == nh or i == 0,
                            line=dict(color=CHINH if b == nh else NEN, width=3 if b == nh else 1.5), customdata=d.so_danh_gia,
                            hovertemplate=ten_nh(b) + ', tuần %{x|%d/%m/%Y}<br>%{y:.0f}% của %{customdata} đánh giá<extra></extra>')
        fig.update_xaxes(tickformat='%m/%Y', showgrid=False, dtick='M1' if ky == 'cung_ky' else 'M3')
        fig.update_yaxes(ticksuffix='%', rangemode='tozero')
        ve(fig, 330, 'tc_tuan')
    st.caption('Biểu đồ theo tuần bỏ các tuần có dưới 15 đánh giá.')


# ==================== Trang 2: So sánh ngân hàng ====================
def trang_so_sanh():
    x = du_lieu_chinh()
    my = x['manh_yeu'][x['manh_yeu'].ky == ky]
    dau_trang('So sánh ngân hàng', 'Mỗi ngân hàng bị phàn nàn nhiều ở đâu.')

    st.subheader('Tỉ lệ phàn nàn theo khía cạnh')
    b = my.pivot(index='bank', columns='khia_canh', values='ti_le')
    b = b.loc[b.mean(axis=1).sort_values().index, b.mean().sort_values(ascending=False).index]
    nguong = b.to_numpy().max() * .7
    fig = go.Figure(go.Heatmap(z=b, x=[ten_kc(k) for k in b.columns], y=[ten_nh(i) for i in b.index], colorscale=THANG_MAU,
                               zmin=0, showscale=False, xgap=3, ygap=3,
                               hovertemplate='%{y}, %{x}: %{z:.1f}%<extra></extra>'))
    for i in b.index:
        for k in b.columns:
            v = b.loc[i, k]
            fig.add_annotation(x=ten_kc(k), y=ten_nh(i), text=pt(v), showarrow=False,
                               font=dict(size=14, color='#fff' if v > nguong else CHU))
    fig.update_xaxes(side='top', showgrid=False)
    fig.update_yaxes(showgrid=False)
    ve(fig, 330, 'ss_nhiet', chu_giai=False)
    st.caption('Đọc theo hàng: trong 100 đánh giá của ngân hàng, bao nhiêu đánh giá phàn nàn về khía cạnh đó. Màu càng đậm càng nhiều.')

    st.subheader('Xếp hạng theo từng khía cạnh')
    k = st.segmented_control('Khía cạnh', list(b.columns), default=b.columns[0], format_func=ten_kc, key='ss_kc',
                             label_visibility='collapsed') or b.columns[0]
    d = my[my.khia_canh == k].sort_values('ti_le')
    fig = go.Figure(go.Bar(y=d.bank.map(ten_nh), x=d.ti_le, orientation='h', width=.55, cliponaxis=False,
                           marker_color=[CHINH if i == nh else NEN for i in d.bank],
                           text=[pt(v, 1) for v in d.ti_le], textposition='outside', customdata=d.so_phan_nan,
                           hovertemplate='%{y}: %{customdata:,} phàn nàn<extra></extra>'))
    fig.update_xaxes(range=[0, d.ti_le.max() * 1.15])
    ve(fig, 280, 'ss_hang', '% đánh giá', chu_giai=False)

    ss = doc('so_sanh_ngan_hang.xlsx')
    if ss is not None:
        with st.expander('Số liệu và kiểm định (toàn bộ dữ liệu)'):
            t = ss['ti_le'].assign(nh=lambda d: d.bank.map(ten_nh), kc=lambda d: d.khia_canh.map(ten_kc))
            st.dataframe(t.pivot(index='kc', columns='nh', values='ti_le_pct').rename_axis('Tỉ lệ phàn nàn (%)')
                         .style.format(decimal=',', precision=1), width='stretch')
            kd = ss['kiem_dinh']
            st.dataframe(pd.DataFrame({
                'Khía cạnh': kd.khia_canh.map(ten_kc), 'Chi-bình phương': kd.chi2.map(so),
                'p (Bonferroni)': kd.p_bonferroni.map(lambda p: '< 0,001' if p < .001 else so(p, 3)),
                'Kết luận': kd.p_bonferroni.map(lambda p: 'Các ngân hàng khác nhau rõ' if p < .05 else 'Chưa thấy khác biệt rõ')}),
                width='stretch', hide_index=True)
            st.caption('Số liệu Giao diện không đáng tin: mô hình chưa nhận ra đúng khía cạnh này trên tập kiểm tra.')


# ==================== Trang 3: Ưu tiên cải thiện ====================
def trang_uu_tien():
    x = du_lieu_chinh()
    my = x['manh_yeu']
    d = my[(my.ky == ky) & (my.bank == nh)].sort_values('chenh_lech')
    yeu, manh = d[d.danh_gia == 'Yếu'].iloc[::-1], d[d.danh_gia == 'Mạnh']
    dau_trang(f'Ưu tiên cải thiện: {ten_nh(nh)}', 'Điểm mạnh, điểm yếu so với 4 ngân hàng còn lại, và việc nên làm trước.')

    ke = lambda q: ', '.join(ten_kc(k).lower() for k in q.khia_canh)
    dau = (yeu if len(yeu) else d.nlargest(1, 'ti_le')).iloc[0]
    with st.container(border=True):
        st.markdown(f'**{"Nên làm trước" if len(yeu) else "Bị phàn nàn nhiều nhất"}: {ten_kc(dau.khia_canh)}.** {pt(dau.ti_le)} đánh giá phàn nàn về việc này, '
                    f'ở 4 ngân hàng khác là {pt(dau.ti_le_khac)}.\n'
                    + (f'- Đang yếu hơn: {ke(yeu)}.\n' if len(yeu) else '- Không có khía cạnh nào yếu hơn rõ rệt.\n')
                    + (f'- Đang mạnh hơn: {ke(manh)}.' if len(manh) else '- Chưa có khía cạnh nào mạnh hơn rõ rệt.'))

    c1, c2 = st.columns(2, gap='large')
    with c1:
        st.subheader('Mạnh, yếu so với nơi khác')
        fig = go.Figure()
        for loai, ten, mau in [('Yếu', 'Yếu hơn', XAU), ('Mạnh', 'Mạnh hơn', TOT), ('Tương đương', 'Tương đương', NEN)]:
            e = d[d.danh_gia == loai]
            if len(e):
                fig.add_bar(y=e.khia_canh.map(ten_kc), x=e.chenh_lech, orientation='h', name=ten, marker_color=mau, width=.55,
                            text=[('+' if v > 0 else '') + so(v) for v in e.chenh_lech], textposition='outside', cliponaxis=False,
                            customdata=e[['ti_le', 'ti_le_khac']],
                            hovertemplate='%{y}: %{customdata[0]:.1f}%<br>Nơi khác: %{customdata[1]:.1f}%<extra></extra>')
        bien = max(d.chenh_lech.abs().max() * 1.6, 1)
        fig.update_xaxes(range=[-bien, bien])
        fig.update_yaxes(categoryorder='array', categoryarray=d.khia_canh.map(ten_kc).tolist())
        fig.add_vline(x=0, line=dict(color=CHU_PHU, width=1))
        ve(fig, 380, 'ut_manh_yeu', 'Chênh lệch (điểm %)')
    with c2:
        st.subheader('Nên làm trước')
        e = d.sort_values('ti_le')
        cao = max(e.khoang_cach_tot_nhat.max(), 3)
        nhan = ['CSKH' if k == 'CSKH' else ten_kc(k) for k in e.khia_canh]
        vi_tri = dat_nhan(e.ti_le / (e.ti_le.max() * 1.22) * 330, e.khoang_cach_tot_nhat / (cao * 1.55) * 300, nhan)
        fig = go.Figure(go.Scatter(
            x=e.ti_le, y=e.khoang_cach_tot_nhat, mode='markers+text', cliponaxis=False,
            text=nhan, textposition=vi_tri,
            marker=dict(size=e.huu_ich.clip(lower=1), sizemode='area', sizeref=2 * max(e.huu_ich.max(), 1) / 44 ** 2, sizemin=7,
                        color=CHINH, opacity=.8, line=dict(color='#fff', width=2)),
            customdata=pd.DataFrame({'a': e.bank_tot_nhat.map(ten_nh), 'b': e.so_phan_nan, 'c': e.huu_ich}),
            hovertemplate='%{text}: %{x:.1f}% phàn nàn<br>Tốt nhất: %{customdata[0]}, cách %{y:.1f} điểm %'
                          '<br>%{customdata[1]} phàn nàn, %{customdata[2]} lượt hữu ích<extra></extra>'))
        fig.update_xaxes(range=[0, e.ti_le.max() * 1.22], ticksuffix='%')
        fig.update_yaxes(range=[-cao * .25, cao * 1.3])
        ve(fig, 380, 'ut_ma_tran', 'Tỉ lệ phàn nàn', 'Cách ngân hàng tốt nhất (điểm %)', chu_giai=False)
    st.caption('Biểu đồ phải: càng gần góc trên bên phải càng nên làm trước. Bong bóng to là được nhiều người bấm "hữu ích".')

    st.subheader('Khách nhắc tới vấn đề nào')
    v = x['van_de']
    v = v[(v.ky == ky) & (v.bank == nh)].sort_values('ti_le')
    nhan = [f'{t}  <b>{pt(p, 1)}</b>' for t, p in zip(v.van_de, v.ti_le)]
    fig = go.Figure()
    fig.add_bar(y=nhan, x=v.ti_le, orientation='h', name=ten_nh(nh), marker_color=CHINH, width=.55, customdata=v.so_binh_luan,
                hovertemplate='%{x:.1f}% (%{customdata} bình luận)<extra></extra>')
    fig.add_scatter(y=nhan, x=v.ti_le_khac, mode='markers', name='4 ngân hàng khác',
                    marker=dict(symbol='line-ns', size=18, line=dict(width=3, color=LUU_Y)),
                    hovertemplate='Nơi khác: %{x:.1f}%<extra></extra>')
    ve(fig, 450, 'ut_van_de', '% số phàn nàn có nhắc tới')
    dc = x['di_cung']
    dc = dc[(dc.ky == ky) & (dc.bank == nh) & (dc.so_phan_nan >= 30)][lambda q: q.ti_le >= 40].nlargest(1, 'ti_le')
    ghep = ''
    if len(dc):
        r = dc.iloc[0]
        ghep = (f' Hay đi cùng nhau nhất: {pt(r.ti_le)} phàn nàn về {ten_kc(r.khia_canh).lower()} '
                f'cũng nhắc {ten_kc(r.kem_theo).lower()}.')
    st.caption('Đếm theo từ khoá nên là số ước lượng.' + ghep)


# ==================== Trang 4: Cảnh báo ====================
def trang_canh_bao():
    x = du_lieu_chinh()
    tt, cb = x['theo_tuan'], x['canh_bao']
    cb = cb[cb.bank == nh]
    dau_trang(f'Cảnh báo: {ten_nh(nh)}', 'Những tuần phàn nàn tăng bất thường so với 8 tuần trước đó.')

    dem = cb.khia_canh.value_counts()
    k = st.segmented_control(
        'Khía cạnh', ['tat_ca'] + sorted(set(tt.khia_canh) - {'tat_ca'}, key=ten_kc), default='tat_ca', key=f'cb_kc_{nh}',
        format_func=lambda k: ten_kc(k) + (f' ({dem[k]})' if k in dem else ''), label_visibility='collapsed') or 'tat_ca'
    d = tt[(tt.bank == nh) & (tt.khia_canh == k)].sort_values('tuan')
    fig = go.Figure()
    fig.add_scatter(x=d.tuan, y=d.nen_so_phan_nan, name='Mức bình thường', mode='lines', line=dict(color=NEN, width=2),
                    hovertemplate='Bình thường: %{y:.0f}<extra></extra>')
    fig.add_scatter(x=d.tuan, y=d.so_phan_nan, name='Số phàn nàn', mode='lines', line=dict(color=CHINH, width=2.5),
                    customdata=d.ti_le, hovertemplate='Phàn nàn: %{y} (%{customdata:.0f}% đánh giá)<extra></extra>')
    t = d[~d.canh_bao & (d.so_phan_nan >= 15) & (d.gap >= 2)]
    a = d[d.canh_bao]
    for e, ten, mau, hinh in [(t, 'Nên theo dõi', LUU_Y, 'diamond'), (a, 'Cảnh báo', XAU, 'triangle-up')]:
        if len(e):
            fig.add_scatter(x=e.tuan, y=e.so_phan_nan, name=ten, mode='markers', customdata=e.gap,
                            marker=dict(color=mau, size=13, symbol=hinh, line=dict(color='#fff', width=1.5)),
                            hovertemplate=ten + ': gấp %{customdata:.1f} lần<extra></extra>')
    fig.update_layout(hovermode='x unified')
    fig.update_xaxes(tickformat='%d/%m/%Y', hoverformat='Tuần %d/%m/%Y', showgrid=False, nticks=7)
    fig.update_yaxes(rangemode='tozero')
    ve(fig, 340, 'cb_tuan', tieu_de_y='Số phàn nàn mỗi tuần')
    with st.expander('Cảnh báo được tính thế nào?'):
        st.markdown('- **Cảnh báo:** có từ 10 phàn nàn, gấp ít nhất 1,5 lần bình thường, và tỉ lệ phàn nàn cũng tăng rõ về mặt thống kê.\n'
                    '- **Nên theo dõi:** số phàn nàn gấp 2 lần nhưng tỉ lệ tăng chưa rõ. Có thể chỉ do tuần đó nhiều người đánh giá hơn.\n'
                    '- Cảnh báo cho biết khi nào và khách nói gì, chưa khẳng định được nguyên nhân.')

    st.subheader('Danh sách cảnh báo')
    if cb.empty:
        st.success(f'{ten_nh(nh)} không có tuần nào bất thường.')
        return
    st.dataframe(pd.DataFrame({
        'Tuần': cb.tuan.map(ngay), 'Khía cạnh': cb.khia_canh.map(ten_kc), 'Số phàn nàn': cb.so_phan_nan,
        'Bình thường': cb.nen_so_phan_nan.round().astype(int), 'Tăng': cb.gap.map(lambda v: f'{so(v)} lần'),
        'Tỉ lệ phàn nàn': [f'{pt(a)} → {pt(b)}' for a, b in zip(cb.nen_ti_le, cb.ti_le)]}), width='stretch', hide_index=True)

    st.subheader('Khách nói gì trong tuần đó')
    i = st.selectbox('Chọn cảnh báo', cb.index, key=f'cb_chon_{nh}',
                     format_func=lambda j: f'Tuần {ngay(cb.tuan[j])}, {ten_kc(cb.khia_canh[j]).lower()}')
    r = cb.loc[i]
    if isinstance(r.cum_tu_noi_bat, str):
        st.markdown('**Cụm từ tăng mạnh:** ' + ' '.join(f':blue-badge[{c.rsplit(" (", 1)[0]}]' for c in r.cum_tu_noi_bat.split('; ')))
    bang_binh_luan(lay_binh_luan(r.khia_canh, r.tuan, r.tuan + pd.Timedelta(days=7)))


# ==================== Trang 5: Theo phiên bản ====================
def trang_phien_ban():
    goc = can('theo_doi_phien_ban.xlsx', 'theo_doi_phien_ban.ipynb')
    dv = doc('do_vung_phien_ban.xlsx')
    dau_trang(f'Theo phiên bản: {ten_nh(nh)}', 'Sau mỗi lần cập nhật app, phàn nàn tăng hay giảm.')
    dai = dv is not None and st.toggle('Bỏ đánh giá quá ngắn (1–2 từ)', key='pb_dai',
                                       help='Đánh giá như "ok", "tốt" thường xuất hiện khi app bật hộp thoại xin chấm sao.')
    x = dv if dai else goc
    sap = lambda d, cot: d.iloc[sorted(range(len(d)), key=lambda i: khoa_phien_ban(d[cot].iloc[i]))]
    d = sap(x['theo_phien_ban'][x['theo_phien_ban'].bank == nh], 'appVersion')
    ss = x['so_sanh_lien_tiep'][x['so_sanh_lien_tiep'].bank == nh]
    doi = ss[ss.ket_luan != 'không khác biệt rõ']

    fig = go.Figure(go.Scatter(x=d.appVersion, y=d.ti_le * 100, mode='lines+markers', name='Tỉ lệ phàn nàn',
                               line=dict(color=CHINH, width=2.5), marker=dict(size=7), customdata=d[['so_danh_gia']],
                               hovertemplate='Phiên bản %{x}: %{y:.0f}%<br>%{customdata[0]} đánh giá<extra></extra>'))
    for ket, ten, mau, hinh in [('TĂNG có ý nghĩa', 'Tăng rõ', XAU, 'triangle-up'), ('GIẢM có ý nghĩa', 'Giảm rõ', TOT, 'triangle-down')]:
        e = d[d.appVersion.isin(doi[doi.ket_luan == ket].pb_sau)]
        if len(e):
            fig.add_scatter(x=e.appVersion, y=e.ti_le * 100, mode='markers', name=ten, hoverinfo='skip',
                            marker=dict(color=mau, size=15, symbol=hinh, line=dict(color='#fff', width=1.5)))
    fig.update_xaxes(type='category', showgrid=False)
    fig.update_yaxes(ticksuffix='%', rangemode='tozero')
    ve(fig, 360, 'pb_chinh', 'Phiên bản')

    st.subheader('Bản cập nhật có thay đổi rõ')
    if doi.empty:
        st.markdown('Không có bản cập nhật nào làm phàn nàn thay đổi rõ rệt.')
    else:
        st.dataframe(pd.DataFrame({
            'Cập nhật': doi.pb_truoc + ' → ' + doi.pb_sau, 'Kết quả': doi.ket_luan.map(lambda v: 'Tăng' if 'TĂNG' in v else 'Giảm'),
            'Tỉ lệ phàn nàn': [f'{pt(a * 100)} → {pt(b * 100)}' for a, b in zip(doi.ti_le_truoc, doi.ti_le_sau)],
            'Lưu ý': [f'Đánh giá ngắn đổi {pt(a * 100)} → {pt(b * 100)}, có thể do app xin chấm sao' if abs(b - a) >= .1 else ''
                      for a, b in zip(doi.ngan_truoc, doi.ngan_sau)]}), width='stretch', hide_index=True)

    if 'theo_khia_canh' in goc:
        st.subheader('Theo khía cạnh')
        kc = goc['theo_khia_canh']
        kc = kc[(kc.bank == nh) & (kc.khia_canh != 'giao_dien')]
        ds = sorted(kc.khia_canh.unique(), key=ten_kc)
        k = st.segmented_control('Khía cạnh', ds, default=ds[0], format_func=ten_kc, key='pb_kc', label_visibility='collapsed') or ds[0]
        e = sap(kc[kc.khia_canh == k], 'pb_sau')
        fig = go.Figure(go.Scatter(x=e.pb_sau, y=e.ti_le_sau * 100, mode='lines+markers', line=dict(color=CHINH, width=2.5),
                                   marker=dict(size=7), hovertemplate='Phiên bản %{x}: %{y:.1f}%<extra></extra>'))
        fig.update_xaxes(type='category', showgrid=False)
        fig.update_yaxes(ticksuffix='%', rangemode='tozero')
        ve(fig, 280, 'pb_khia_canh', 'Phiên bản', chu_giai=False)
        r = kc[kc.ket_luan == 'TĂNG có ý nghĩa']
        st.caption('Tăng rõ sau cập nhật: ' + '; '.join(f'{ten_kc(i.khia_canh)} ở bản {i.pb_sau}' for i in r.itertuples()) + '.'
                   if len(r) else 'Không có khía cạnh nào tăng rõ sau cập nhật.')

    with st.expander('Số liệu chi tiết và kiểm định'):
        st.markdown('So từng cặp phiên bản liền nhau: kiểm định z hai tỉ lệ, hiệu chỉnh Benjamini–Hochberg.')
        st.dataframe(pd.DataFrame({
            'Cập nhật': ss.pb_truoc + ' → ' + ss.pb_sau, 'Trước': (ss.ti_le_truoc * 100).map(pt), 'Sau': (ss.ti_le_sau * 100).map(pt),
            'Đánh giá trước': ss.n_truoc, 'Đánh giá sau': ss.n_sau, 'p hiệu chỉnh': ss.p_hieu_chinh.map(lambda p: '< 0,001' if p < .001 else so(p, 3)),
            'Kết luận': ss.ket_luan.map({'TĂNG có ý nghĩa': 'Tăng rõ', 'GIẢM có ý nghĩa': 'Giảm rõ'}).fillna('Chưa rõ')}),
            width='stretch', hide_index=True)
        if dv is not None:
            dc = dv['doi_chieu'][dv['doi_chieu'].bank == nh]
            if len(dc):
                st.markdown('Kiểm tra lại khi bỏ đánh giá 1–2 từ:')
                mt = lambda a, b: 'Không đủ dữ liệu' if pd.isna(a) else f'{pt(a * 100)} → {pt(b * 100)}'
                rut = {'TĂNG có ý nghĩa': 'Tăng rõ', 'GIẢM có ý nghĩa': 'Giảm rõ', 'không khác biệt rõ': 'Chưa rõ'}
                st.dataframe(pd.DataFrame({
                    'Cập nhật': dc.pb_truoc + ' → ' + dc.pb_sau,
                    'Tất cả đánh giá': [mt(a, b) for a, b in zip(dc.ti_le_truoc, dc.ti_le_sau)], 'Kết luận': dc.ket_luan.map(rut),
                    'Bỏ đánh giá ngắn': [mt(a, b) for a, b in zip(dc.ti_le_truoc_dai, dc.ti_le_sau_dai)],
                    'Kết luận khi bỏ': dc.ket_luan_dai.map(rut).fillna('Không đủ dữ liệu')}), width='stretch', hide_index=True)


# ==================== Trang 6: Bình luận ====================
def trang_binh_luan():
    dau_trang(f'Bình luận: {ten_nh(nh)}', 'Đọc trực tiếp các đánh giá 1–2 sao, mới nhất trước.')
    c1, c2 = st.columns(2)
    k = c1.selectbox('Khía cạnh', ['tat_ca'] + sorted(set(TEN_KC) - {'tat_ca', 'other', 'giao_dien'}, key=ten_kc), format_func=ten_kc, key='bl_kc')
    tk = c2.text_input('Tìm từ khoá', placeholder='Ví dụ: otp, bảo trì', key='bl_tk')
    tu = '2026-08-26' if ky == 'cung_ky' else None
    bl = lay_binh_luan(k, tu, '2100-01-01', tk)
    st.caption(f'{so(len(bl), 0)} bình luận' + (', đang hiện 300 bình luận mới nhất' if len(bl) > 300 else '')
               + '. Khía cạnh do mô hình xếp nên có thể sai.')
    if len(bl):
        bang_binh_luan(bl.head(300), 620)


# ==================== Trang 7: Trích ý kiến ====================
HUONG_DAN = (
    'Bạn là hệ thống phân tích đánh giá ứng dụng ngân hàng. Đọc đánh giá và trích các cặp (khía cạnh, ý kiến).\n'
    'Khía cạnh hợp lệ: dangnhap_xacthuc (đăng nhập, OTP, sinh trắc), chuyentien_thanhtoan (chuyển tiền, thanh toán), '
    'giao_dien (giao diện, thao tác), tocdo_error (tốc độ, lỗi, treo), CSKH (chăm sóc khách hàng, tổng đài), '
    'phi (phí), other (khác).\n'
    'y_kien phải là cụm từ chép nguyên văn từ đánh giá (null nếu ý kiến chỉ ngầm hiểu). '
    'cam_xuc là tich_cuc hoặc tieu_cuc hoặc trung_tinh.\n'
    'Chỉ trả về một mảng JSON, ví dụ: [{"khia_canh": "phi", "y_kien": "phí thì cao", "cam_xuc": "tieu_cuc"}]. '
    'Nếu không có khía cạnh nào, trả về [].'
)  # phải giống hệt câu lệnh lúc huấn luyện trong notebook


@st.cache_resource(show_spinner='Đang nạp Qwen3 + LoRA (lần đầu mất vài phút)...')
def nap_mo_hinh():
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if torch.cuda.is_available():
        thiet_bi, kieu = 'cuda', torch.float16
    elif torch.backends.mps.is_available():
        thiet_bi, kieu = 'mps', torch.float16
    else:
        thiet_bi, kieu = 'cpu', torch.float32
    tok = AutoTokenizer.from_pretrained(MO_HINH_GOC)
    model = AutoModelForCausalLM.from_pretrained(MO_HINH_GOC, torch_dtype=kieu).to(thiet_bi)
    model = PeftModel.from_pretrained(model, str(ADAPTER)).merge_and_unload().eval()
    return tok, model, thiet_bi


def trich(text):
    import torch
    tok, model, thiet_bi = nap_mo_hinh()
    tin_nhan = [{'role': 'system', 'content': HUONG_DAN}, {'role': 'user', 'content': f'Đánh giá: {text}'}]
    p = tok.apply_chat_template(tin_nhan, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    enc = tok(p, return_tensors='pt').to(thiet_bi)
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=256, do_sample=False,
                             eos_token_id=tok.convert_tokens_to_ids('<|im_end|>'))
    s = tok.decode(out[0, enc['input_ids'].shape[1]:], skip_special_tokens=True)
    s = re.sub(r'<think>.*?</think>', '', s, flags=re.S)
    m = re.search(r'\[.*\]', s, flags=re.S)
    return s, (m.group(0) if m else None)


def hien_y_kien(chuoi_json):
    """Hiện kết quả trích: khía cạnh, cảm xúc, cụm từ khách viết."""
    try:
        cap = json.loads(chuoi_json) if isinstance(chuoi_json, str) else []
    except json.JSONDecodeError:
        st.markdown('Mô hình trả về kết quả không đọc được.')
        return
    if not cap:
        st.markdown('Không tìm thấy ý kiến nào.')
    for c in cap:
        st.markdown(f"**{ten_kc(c.get('khia_canh'))}** {CAM_XUC.get(c.get('cam_xuc'), '')}  \n"
                    + (f"“{c['y_kien']}”" if c.get('y_kien') else ':gray[Khách nói ngầm, không có cụm từ cụ thể]'))


# ---------- Mô hình nhẹ (TF-IDF + hồi quy logistic), chạy tức thì ----------
@st.cache_resource(show_spinner=False)
def doc_mo_hinh_nhe(duong_dan, mtime):
    return json.loads(Path(duong_dan).read_text(encoding='utf-8'))


def lam_sach(t, mh):
    """Chuẩn hoá câu giống lúc huấn luyện: chữ thường, emoji, teencode, lặp chữ."""
    t = unicodedata.normalize('NFC', t).lower()
    for e, w in {'👍': ' tốt ', '👎': ' tệ ', '❤️': ' thích ', '🥰': ' thích ', '😍': ' thích ', '😡': ' bực ',
                 '🤬': ' bực ', '😠': ' bực ', '😢': ' buồn ', '😭': ' buồn '}.items():
        t = t.replace(e, w)
    t = re.sub(r'([^\W\d_])\1{2,}', r'\1', t)
    t = re.sub(r'[^\w\s.,!?%]', ' ', t)
    mau = r'\b(' + '|'.join(map(re.escape, sorted(mh['thay_the'], key=len, reverse=True))) + r')\b'
    return re.sub(r'\s+', ' ', re.sub(mau, lambda m: mh['thay_the'][m[0]], t)).strip()


def tinh_diem(t, goi):
    """TF-IDF (1-2 từ, sublinear, chuẩn hoá L2) rồi hồi quy logistic; trả về xác suất từng nhãn, None nếu không có từ nào quen."""
    tu = re.findall(r'\w+', t)
    dem = {}
    for c in tu + [' '.join(p) for p in zip(tu, tu[1:])]:
        if c in goi['tu_vung']:
            dem[c] = dem.get(c, 0) + 1
    if not dem:
        return None
    w = {c: (1 + math.log(n)) * goi['tu_vung'][c][0] for c, n in dem.items()}
    do_dai = math.sqrt(sum(v * v for v in w.values()))
    return [1 / (1 + math.exp(-(b + sum(v / do_dai * goi['tu_vung'][c][j + 1] for c, v in w.items()))))
            for j, b in enumerate(goi['he_so_chan'])]


def phan_tich_nhanh(cau, mh):
    """Trả về danh sách {khia_canh, doan, khen, diem, chac}; khen là xác suất từ 0 đến 1.
    Không khía cạnh nào vượt ngưỡng thì trả về khía cạnh gần nhất với chac=False."""
    ca_cau = lam_sach(cau, mh)
    p = tinh_diem(ca_cau, mh['kc'])
    if p is None:
        return []
    doan = [(d.strip(), lam_sach(d, mh)) for d in re.split(mh['mau_tach'], unicodedata.normalize('NFC', cau), flags=re.I) if d.strip()]
    doan = [(goc, sach, q) for goc, sach in doan if (q := tinh_diem(sach, mh['kc']))] or [(cau, ca_cau, p)]
    khen_cau = (tinh_diem(ca_cau, mh['cx']) or [.5])[0]
    w, ra = mh['trong_so_doan_cx'], []
    for j, k in enumerate(mh['khia_canh']):
        if k == 'giao_dien':
            continue
        goc, sach, q = max(doan, key=lambda d: d[2][j])
        diem = (p[j] + q[j]) / 2 if mh['dung_doan'] else p[j]
        ra.append({'khia_canh': k, 'doan': goc, 'khen': w * (tinh_diem(sach, mh['cx']) or [.5])[0] + (1 - w) * khen_cau,
                   'diem': diem, 'chac': diem >= mh['nguong']})
    ra.sort(key=lambda r: -r['diem'])
    return [r for r in ra if r['chac']] or [r for r in ra[:1] if r['diem'] >= mh['nguong'] * .6]


def hien_nhanh(kq):
    if not kq:
        st.markdown('Câu này không nhắc tới điều gì mô hình biết. Thử thêm chi tiết, ví dụ đăng nhập, chuyển tiền, phí.')
    elif not kq[0]['chac']:
        st.markdown(':gray[Mô hình không chắc, đây là phỏng đoán gần nhất:]')
    for r in kq:
        # gần 50/50 thì nói thẳng là chưa rõ thay vì đoán bừa
        cx = CAM_XUC['tich_cuc'] if r['khen'] >= .6 else CAM_XUC['tieu_cuc'] if r['khen'] <= .4 else ':gray-badge[Chưa rõ khen hay chê]'
        ten = 'Nhận xét chung' if r['khia_canh'] == 'other' else ten_kc(r['khia_canh'])
        doan = re.sub(r'([\\`*_{}\[\]<>#$~:|])', r'\\\1', r['doan'])      # không để ký tự của khách thành định dạng
        st.markdown(f'**{ten}** {cx}  \n“{doan}”')


def qwen_con_thieu():
    return ([t for t in ('torch', 'transformers', 'peft', 'accelerate') if find_spec(t) is None],
            not (ADAPTER / 'adapter_config.json').exists())


def trang_trich():
    dau_trang('Trích ý kiến', 'Gõ một đánh giá để biết khách nói về điều gì, khen hay chê, ở đoạn nào.')
    kieu = st.segmented_control('Nguồn', ['Câu mới', 'Câu có sẵn'], default='Câu mới', key='tr_kieu',
                                label_visibility='collapsed') or 'Câu mới'
    if kieu == 'Câu có sẵn':
        dd = can('ket_qua_qwen3_lora.xlsx', 'qwen3_lora_trich_y_kien.ipynb')['du_doan_test']
        loc = st.radio('Hiện', ['Tất cả', 'Đúng hoàn toàn', 'Có chỗ sai'], horizontal=True, key='tr_loc')
        dung = dd.dung_hoan_toan.astype(bool)
        dd = dd if loc == 'Tất cả' else dd[dung] if loc == 'Đúng hoàn toàn' else dd[~dung]
        i = st.selectbox(f'Chọn một trong {len(dd)} đánh giá', dd.index, key=f'tr_cau_{loc}',
                         format_func=lambda j: f'{ten_nh(dd.bank[j])}: {che_thong_tin(str(dd.text[j]))[:110]}')
        r = dd.loc[i]
        with st.container(border=True):
            st.markdown(f':gray[{ten_nh(r.bank)}]  \n{che_thong_tin(str(r.text))}')
        c1, c2 = st.columns(2)
        with c1.container(border=True, height='stretch'):
            st.markdown(':gray[Mô hình Qwen3 trích được]')
            hien_y_kien(r.mo_hinh_sinh)
        with c2.container(border=True, height='stretch'):
            st.markdown(':gray[Đáp án nhóm gán]')
            hien_y_kien(r.dap_an)
        st.caption('Kết quả đã chạy sẵn trên 95 câu trong tập kiểm tra, mô hình chưa từng học các câu này.')
        return

    f = THU_MUC / 'mo_hinh_nhe.json'
    if not f.exists():
        st.info('Thiếu file `du_lieu/mo_hinh_nhe.json`. Chạy notebook `tao_mo_hinh_nhe_cau_moi.ipynb` rồi chép file vào `du_lieu`.')
        st.stop()
    mh = doc_mo_hinh_nhe(str(f), f.stat().st_mtime)
    vd = ['Chuyển tiền nhanh nhưng tháng nào cũng bị trừ phí', 'Đăng nhập bằng vân tay hay lỗi, gọi tổng đài chờ mãi không ai nghe',
          'App dùng rất tốt, tiện lợi']
    st.pills('Câu mẫu', vd, key='tr_mau',
             on_change=lambda: st.session_state.update(tr_text=st.session_state.tr_mau or ''))
    with st.form('tr_form', border=False):
        text = st.text_area('Đánh giá của khách', key='tr_text', height=100, max_chars=1000, placeholder='Gõ hoặc dán đánh giá vào đây')
        thieu_tv, thieu_ad = qwen_con_thieu()
        dung_qwen = False
        if not (thieu_tv or thieu_ad):
            dung_qwen = st.toggle('Dùng Qwen3 (chậm hơn, tự viết ra cụm từ)', key='tr_qwen')
        st.form_submit_button('Phân tích', type='primary')
    if not text.strip():
        return
    sach = che_thong_tin(text.strip())
    with st.container(border=True):
        if dung_qwen:
            try:
                tho, js = trich(sach)
            except Exception as e:      # thiếu bộ nhớ, mất mạng khi tải mô hình, sai phiên bản thư viện...
                st.error(f'Chưa chạy được Qwen3: {e}')
                return
            hien_y_kien(js) if js else st.markdown('Mô hình trả về kết quả không đọc được.')
        else:
            hien_nhanh(phan_tich_nhanh(sach, mh))
    if not dung_qwen:
        d = mh['diem_test']
        st.caption(f'Trên 95 câu kiểm tra: nhận khía cạnh đạt macro-F1 {so(d["macro_f1"], 2)}, đúng khen/chê {pt(d["khen_che_dung"] * 100)}. '
                   'Kết quả vẫn có thể sai. Không nhận diện khía cạnh Giao diện vì có quá ít câu mẫu.')
        with st.expander('Mô hình nào đang chạy?'):
            st.markdown('Mô hình nhẹ (TF-IDF + hồi quy logistic) học từ các câu nhóm gán tay, trả kết quả ngay. '
                        'Nó chọn đoạn liên quan nhất trong câu. Mô hình Qwen3 + LoRA của nhóm tự viết ra cụm từ, '
                        'nhưng nặng khoảng 4 GB nên chỉ xem kết quả chạy sẵn ở mục "Câu có sẵn".')


# ==================== Trang 8: Độ tin cậy ====================
def trang_do_tin_cay():
    x = can('ket_qua_qwen3_lora.xlsx', 'qwen3_lora_trich_y_kien.ipynb')
    kq = x['so_sanh'].set_index('mo_hinh')
    goc, lora = kq.iloc[0], kq.iloc[-1]
    dau_trang('Độ tin cậy', 'Số liệu trong dashboard đáng tin tới đâu.')
    with st.container(border=True):
        st.markdown('**Cần nhớ khi đọc số liệu**\n'
                    '- Khía cạnh do mô hình đoán (BiLSTM + Word2Vec, macro-F1 0,57 trên tập kiểm tra), nên từng câu có thể sai. Nên nhìn xu hướng.\n'
                    '- Khía cạnh Giao diện không được dùng để so sánh, vì mô hình chưa nhận ra đúng.\n'
                    '- Dữ liệu mỗi ngân hàng bắt đầu ở thời điểm khác nhau. Chọn kỳ "Gần đây" để so công bằng.\n'
                    '- Người viết đánh giá không đại diện cho toàn bộ khách hàng.')
    tg = du_lieu_chinh()['thoi_gian']
    bang(pd.DataFrame({'Ngân hàng': tg.bank.map(ten_nh), 'Từ ngày': tg.tu_ngay.map(ngay), 'Đến ngày': tg.den_ngay.map(ngay),
                       'Số đánh giá': tg.so_danh_gia}))

    st.subheader('Mô hình trích ý kiến (Qwen3-1.7B + LoRA)')
    c = st.columns(3)
    c[0].metric('Nhận đúng khía cạnh (F1)', so(lora.F1_khia_canh_micro, 2), f'{so(lora.F1_khia_canh_micro - goc.F1_khia_canh_micro, 2)} so với chưa huấn luyện', border=True)
    c[1].metric('Đúng cả khía cạnh và cụm từ (F1)', so(lora.F1_cap_khop_gan_dung, 2), f'{so(lora.F1_cap_khop_gan_dung - goc.F1_cap_khop_gan_dung, 2)} so với chưa huấn luyện', border=True,
                help='Cụm từ được tính đúng khi khớp gần đúng với đáp án.')
    c[2].metric('Cụm từ không có trong câu', pt(lora.ti_le_y_kien_khong_co_trong_cau * 100), f'{so((lora.ti_le_y_kien_khong_co_trong_cau - goc.ti_le_y_kien_khong_co_trong_cau) * 100, 0)} điểm % so với chưa huấn luyện',
                delta_color='inverse', border=True)
    c1, c2 = st.columns(2, gap='large')
    with c1:
        st.markdown('**Trước và sau huấn luyện (F1)**')
        cot = {'F1_khia_canh_micro': 'Khía cạnh', 'F1_cap_khop_gan_dung': 'Khía cạnh + cụm từ (gần đúng)',
               'F1_cap_khop_y_het': 'Khía cạnh + cụm từ (y hệt)', 'F1_bo_ba_kem_cam_xuc': 'Thêm cả cảm xúc'}
        fig = go.Figure()
        for r, ten, mau in [(lora, 'Đã huấn luyện', CHINH), (goc, 'Chưa huấn luyện', NEN)]:
            fig.add_bar(y=list(cot.values()), x=[r[k] for k in cot], orientation='h', name=ten, marker_color=mau, cliponaxis=False,
                        text=[so(r[k], 2) for k in cot], textposition='outside', hovertemplate='%{y}: %{x:.2f}<extra>' + ten + '</extra>')
        fig.update_layout(barmode='group', bargap=.3)
        fig.update_xaxes(range=[0, 1])
        fig.update_yaxes(autorange='reversed')
        ve(fig, 340, 'tc_so_sanh')
    with c2:
        st.markdown('**Từng khía cạnh sau huấn luyện (F1)**')
        f = x['f1_khia_canh'].sort_values('F1')
        fig = go.Figure(go.Bar(y=f.khia_canh.map(ten_kc), x=f.F1, orientation='h', marker_color=CHINH, width=.55, cliponaxis=False,
                               text=[so(v, 2) for v in f.F1], textposition='outside', hovertemplate='%{y}: %{x:.2f}<extra></extra>'))
        fig.update_xaxes(range=[0, 1])
        ve(fig, 340, 'tc_f1_kc', chu_giai=False)
    with st.expander('Thông số kỹ thuật'):
        c1, c2 = st.columns(2)
        c1.markdown(f'- Huấn luyện: {so(lora.phut_huan_luyen)} phút, {so(lora.GB_GPU_huan_luyen)} GB GPU\n'
                    f'- Trích 1.000 đánh giá: {so(lora.giay_suy_luan_1000_mau / 60, 0)} phút, {so(lora.GB_GPU_suy_luan)} GB GPU\n'
                    f'- Kết quả đúng định dạng JSON: {pt(lora.json_hop_le * 100)}')
        l = x['loss']
        c1.dataframe(l.rename(columns={'epoch': 'Epoch', 'loss_train': 'Loss train', 'loss_val': 'Loss val'}).round(3), hide_index=True)
        c2.dataframe(x['tham_so'].astype(str).rename(columns={'tham_so': 'Tham số', 'gia_tri': 'Giá trị'}), width='stretch', hide_index=True)


# ==================== Khung chung ====================
trang = st.navigation({
    'Tổng quan': [st.Page(trang_tinh_hinh_chung, title='Tình hình chung', icon=':material/dashboard:', default=True, url_path='tinh-hinh-chung'),
                  st.Page(trang_so_sanh, title='So sánh ngân hàng', icon=':material/compare_arrows:', url_path='so-sanh')],
    'Ngân hàng đang xem': [st.Page(trang_uu_tien, title='Ưu tiên cải thiện', icon=':material/flag:', url_path='uu-tien'),
                           st.Page(trang_canh_bao, title='Cảnh báo', icon=':material/notifications:', url_path='canh-bao'),
                           st.Page(trang_phien_ban, title='Theo phiên bản', icon=':material/history:', url_path='phien-ban'),
                           st.Page(trang_binh_luan, title='Bình luận', icon=':material/chat:', url_path='binh-luan')],
    'Mô hình': [st.Page(trang_trich, title='Trích ý kiến', icon=':material/format_quote:', url_path='trich-y-kien'),
                st.Page(trang_do_tin_cay, title='Độ tin cậy', icon=':material/verified:', url_path='do-tin-cay')],
})
with st.sidebar:
    nh = st.selectbox('Ngân hàng đang xem', list(TEN_NH), format_func=ten_nh, key='nh')
    ky = st.radio('Thời gian', list(TEN_KY), format_func=TEN_KY.get, key='ky',
                  help='"Gần đây" chỉ lấy giai đoạn cả 5 ngân hàng đều có dữ liệu, nên so sánh công bằng hơn. '
                       'Trang Cảnh báo và Theo phiên bản luôn dùng toàn bộ dữ liệu.')
    st.caption('Phàn nàn = đánh giá 1–2 sao trên Google Play. Dữ liệu đến 07/12/2026.')
trang.run()
