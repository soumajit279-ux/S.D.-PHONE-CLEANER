"""Clean Blue & White Windows 11 QSS theme for S.D.PHONE CLEANER."""

BLUE_WHITE_QSS = """
QMainWindow, QDialog {
    background-color: #061A40;
    color: #0F172A;
    font-family: "Segoe UI", "Nirmala UI", "Segoe UI Emoji", Arial, sans-serif;
    font-size: 13px;
}

QDialog {
    background-color: #EFF6FF;
}

QLabel {
    color: #0F172A;
    background-color: transparent;
}

QStackedWidget, QWidget#PageContainer, QWidget#DashboardPage, QWidget#ScrollViewport {
    background-color: transparent;
}

QWidget#Sidebar {
    background-color: rgba(255, 255, 255, 0.94);
    border-right: 1.5px solid #38BDF8;
}

QLabel#BrandTitle {
    color: #0B57D0;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 0.4px;
}

QLabel#BrandSub {
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
}

QPushButton#NavBtn {
    text-align: left;
    padding: 11px 14px;
    border-radius: 10px;
    border: none;
    background-color: transparent;
    color: #334155;
    font-weight: 600;
    font-size: 13px;
}

QPushButton#NavBtn:hover {
    background-color: #EFF6FF;
    color: #0B57D0;
}

QPushButton#NavBtn[active="true"] {
    background-color: #1A73E8;
    color: #FFFFFF;
}

QFrame#TopBar {
    background-color: rgba(255, 255, 255, 0.95);
    border-bottom: 1.5px solid #38BDF8;
}

QFrame#Card {
    background-color: rgba(255, 255, 255, 0.95);
    border: 1.5px solid #7DD3FC;
    border-radius: 15px;
}

QFrame#BlueBanner {
    background-color: rgba(232, 240, 254, 0.94);
    border: 1.5px solid #60A5FA;
    border-radius: 12px;
}

QLabel#SectionTitle {
    font-size: 18px;
    font-weight: 800;
    color: #FFFFFF;
}

QLabel#MutedText {
    color: #E0F2FE;
    font-size: 12px;
}

QFrame#TopBar QLabel#MutedText, QFrame#Card QLabel#MutedText, QDialog QLabel#MutedText {
    color: #475569;
}

QPushButton#PrimaryBtn {
    background-color: #1A73E8;
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 9px 18px;
    font-weight: 700;
}

QPushButton#PrimaryBtn:hover {
    background-color: #0B57D0;
}

QPushButton#PrimaryBtn:disabled {
    background-color: #93C5FD;
    color: #EFF6FF;
}

QPushButton#SecondaryBtn {
    background-color: #E8F0FE;
    color: #0B57D0;
    border: 1px solid #BFDBFE;
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton#SecondaryBtn:hover {
    background-color: #DBEAFE;
}

QPushButton#ToolTileBtn {
    background-color: #F0F6FF;
    color: #0F172A;
    border: 1.5px solid #93C5FD;
    border-radius: 11px;
    padding: 10px 14px;
    font-family: "Segoe UI", "Nirmala UI", "Segoe UI Emoji", Arial, sans-serif;
    font-size: 13px;
    font-weight: 700;
    text-align: left;
}

QPushButton#ToolTileBtn:hover {
    background-color: #DBEAFE;
    border-color: #1A73E8;
    color: #0B57D0;
}

QPushButton#DangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 9px 16px;
    font-weight: 700;
}

QPushButton#DangerBtn:hover {
    background-color: #B91C1C;
}

QPushButton#DangerBtn:disabled {
    background-color: #FCA5A5;
    color: #FEF2F2;
}

QPushButton#FilterChip {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 16px;
    padding: 6px 14px;
    font-weight: 600;
}

QPushButton#FilterChip:hover {
    border-color: #1A73E8;
    color: #1A73E8;
}

QPushButton#FilterChip[active="true"] {
    background-color: #1A73E8;
    color: #FFFFFF;
    border-color: #1A73E8;
}

QComboBox, QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 7px 10px;
    color: #0F172A;
}

QComboBox:focus, QLineEdit:focus {
    border: 1.5px solid #1A73E8;
}

QTableWidget {
    background-color: rgba(255, 255, 255, 0.84);
    alternate-background-color: rgba(239, 246, 255, 0.72);
    color: #0F172A;
    border: 1.5px solid #93C5FD;
    border-radius: 12px;
    gridline-color: #DBEAFE;
    selection-background-color: #DBEAFE;
    selection-color: #0B57D0;
}

QTableWidget::item {
    color: #1E293B;
    padding: 6px;
}

QTableWidget::item:selected {
    background-color: #DBEAFE;
    color: #0B57D0;
}

QTableCornerButton::section {
    background-color: #F8FAFC;
    border: none;
}

QListWidget {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #DCE6F5;
    border-radius: 10px;
    padding: 6px;
}

QListWidget::item {
    color: #1E293B;
    padding: 6px;
    border-bottom: 1px solid #F1F5F9;
}

QCheckBox {
    color: #1E293B;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #94A3B8;
    border-radius: 4px;
    background-color: #FFFFFF;
}

QCheckBox::indicator:checked {
    background-color: #1A73E8;
    border-color: #1A73E8;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #334155;
    font-weight: 700;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #DCE6F5;
}

QProgressBar {
    background-color: #E2E8F0;
    border-radius: 6px;
    height: 10px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #1A73E8;
    border-radius: 6px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background: #F1F5F9;
    width: 10px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #CBD5E1;
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}

QScrollBar:horizontal {
    background: #F1F5F9;
    height: 10px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal {
    background: #CBD5E1;
    border-radius: 5px;
    min-width: 24px;
}
"""
