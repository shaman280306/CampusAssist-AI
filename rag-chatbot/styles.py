def get_custom_css(theme: str = "dark") -> str:
    """
    Returns the Midnight Intelligence Interface design system CSS.
    Engineered with sophisticated glassmorphism, precise hierarchy,
    and academic-grade aesthetic polish.
    """
    if theme == "light":
        bg_color = "#F8FAFC"
        secondary_bg = "#FFFFFF"
        surface = "#F1F5F9"
        elevated_surface = "#FFFFFF"
        border_color = "rgba(79, 140, 255, 0.22)"
        text_primary = "#0F172A"
        text_secondary = "#475569"
        accent_blue = "#2563EB"
        accent_cyan = "#0284C7"
        highlight = "#4F46E5"
        card_shadow = "0 4px 16px rgba(15, 23, 42, 0.06)"
        header_gradient = "linear-gradient(135deg, #1E3A8A 0%, #2563EB 50%, #0284C7 100%)"
    else:
        # Midnight Intelligence Palette
        bg_color = "#080D19"
        secondary_bg = "#0D1526"
        surface = "#111C30"
        elevated_surface = "#17243A"
        border_color = "rgba(79, 140, 255, 0.16)"
        text_primary = "#F1F5FF"
        text_secondary = "#9AA9C1"
        accent_blue = "#4F8CFF"
        accent_cyan = "#21D4FD"
        highlight = "#8B9CFF"
        card_shadow = "0 8px 24px rgba(0, 0, 0, 0.35)"
        header_gradient = "linear-gradient(135deg, #0B132B 0%, #17243A 50%, #1E3A8A 100%)"

    return f"""
    <style>
        /* ── Base Layout & Fonts ────────────────────────── */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Manrope:wght@500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {text_primary};
        }}

        h1, h2, h3, h4, .brand-title {{
            font-family: 'Manrope', 'Inter', sans-serif;
            font-weight: 700;
            letter-spacing: -0.02em;
        }}

        .code-font {{
            font-family: 'JetBrains Mono', monospace;
        }}

        .stApp {{
            background-color: {bg_color};
        }}

        /* ── Sidebar Redesign ──────────────────────────── */
        section[data-testid="stSidebar"] {{
            background-color: {secondary_bg} !important;
            border-right: 1px solid {border_color};
        }}

        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 2rem;
        }}

        /* ── Master Header Banner ──────────────────────── */
        .campus-master-banner {{
            background: {header_gradient};
            border: 1px solid {border_color};
            border-radius: 16px;
            padding: 24px 28px;
            margin-bottom: 24px;
            box-shadow: {card_shadow};
            position: relative;
            overflow: hidden;
        }}

        .campus-master-banner::before {{
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 2px;
            background: linear-gradient(90deg, {accent_blue}, {accent_cyan}, {highlight});
        }}

        .campus-master-banner h1 {{
            color: #FFFFFF !important;
            font-size: 2.1rem;
            margin: 0;
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .campus-master-banner .tagline {{
            color: {accent_cyan} !important;
            font-size: 0.88rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-top: 4px;
        }}

        .campus-master-banner .desc {{
            color: #E2E8F0 !important;
            font-size: 0.96rem;
            margin-top: 8px;
            max-width: 800px;
            line-height: 1.5;
        }}

        /* ── Metric Cards ──────────────────────────────── */
        .stat-card {{
            background: {surface};
            border: 1px solid {border_color};
            border-radius: 14px;
            padding: 20px;
            box-shadow: {card_shadow};
            transition: transform 0.2s ease, border-color 0.2s ease;
            position: relative;
            overflow: hidden;
        }}

        .stat-card:hover {{
            transform: translateY(-2px);
            border-color: {accent_blue};
        }}

        .stat-card .val {{
            font-size: 2.1rem;
            font-weight: 800;
            color: {accent_blue};
            line-height: 1.1;
            font-family: 'Manrope', sans-serif;
        }}

        .stat-card .lbl {{
            font-size: 0.82rem;
            color: {text_secondary};
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-top: 6px;
        }}

        .stat-card .sub {{
            font-size: 0.78rem;
            color: {accent_cyan};
            margin-top: 4px;
        }}

        /* ── Content Containers ────────────────────────── */
        .surface-container {{
            background: {surface};
            border: 1px solid {border_color};
            border-radius: 14px;
            padding: 22px;
            margin-bottom: 20px;
            box-shadow: {card_shadow};
        }}

        .surface-container h3 {{
            color: {text_primary};
            margin-top: 0;
        }}

        /* ── Action Cards ──────────────────────────────── */
        .action-card {{
            background: {elevated_surface};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 18px 20px;
            margin-bottom: 12px;
            transition: all 0.2s ease;
            cursor: pointer;
        }}

        .action-card:hover {{
            border-color: {accent_cyan};
            transform: translateY(-2px);
        }}

        .action-card .title {{
            font-weight: 700;
            font-size: 1.02rem;
            color: {text_primary};
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        .action-card .desc {{
            font-size: 0.85rem;
            color: {text_secondary};
            margin-top: 4px;
            line-height: 1.4;
        }}

        /* ── Evidence Badges ───────────────────────────── */
        .evidence-badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 6px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            margin-right: 6px;
            margin-bottom: 6px;
        }}

        .evidence-verified {{
            background: rgba(16, 185, 129, 0.15);
            color: #10B981;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }}

        .evidence-general {{
            background: rgba(79, 140, 255, 0.15);
            color: {accent_blue};
            border: 1px solid rgba(79, 140, 255, 0.35);
        }}

        .evidence-insufficient {{
            background: rgba(245, 158, 11, 0.15);
            color: #F59E0B;
            border: 1px solid rgba(245, 158, 11, 0.35);
        }}

        /* ── Citation Card ─────────────────────────────── */
        .citation-box {{
            background: {elevated_surface};
            border-left: 3px solid {accent_cyan};
            border-radius: 0 8px 8px 0;
            padding: 12px 16px;
            margin-top: 10px;
            margin-bottom: 10px;
            font-size: 0.88rem;
            border-top: 1px solid {border_color};
            border-right: 1px solid {border_color};
            border-bottom: 1px solid {border_color};
        }}

        .citation-box .meta {{
            font-weight: 700;
            color: {accent_cyan};
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 4px;
        }}

        .citation-box .snippet {{
            color: {text_secondary};
            font-style: italic;
            line-height: 1.45;
        }}

        /* ── Timeline Display ──────────────────────────── */
        .timeline-item {{
            border-left: 2px solid {accent_blue};
            padding-left: 18px;
            margin-bottom: 18px;
            position: relative;
        }}

        .timeline-item::before {{
            content: "";
            position: absolute;
            left: -7px;
            top: 2px;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            background: {accent_cyan};
            border: 2px solid {bg_color};
        }}

        .timeline-item .date {{
            font-weight: 700;
            color: {accent_cyan};
            font-size: 0.85rem;
            font-family: 'JetBrains Mono', monospace;
        }}

        .timeline-item .event {{
            font-weight: 600;
            font-size: 1.05rem;
            color: {text_primary};
            margin-top: 2px;
        }}

        .timeline-item .doc-ref {{
            font-size: 0.78rem;
            color: {text_secondary};
            margin-top: 2px;
        }}

        /* ── Study Flashcard ───────────────────────────── */
        .flashcard-box {{
            background: {elevated_surface};
            border: 1px solid {border_color};
            border-radius: 14px;
            padding: 28px;
            text-align: center;
            min-height: 180px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-shadow: {card_shadow};
            position: relative;
        }}

        .flashcard-box .term {{
            font-size: 1.35rem;
            font-weight: 700;
            color: {accent_cyan};
            margin-bottom: 12px;
        }}

        .flashcard-box .def {{
            font-size: 1.02rem;
            color: {text_primary};
            line-height: 1.6;
        }}

        /* ── Scrollbars & Utilities ────────────────────── */
        ::-webkit-scrollbar {{
            width: 7px;
            height: 7px;
        }}
        ::-webkit-scrollbar-track {{
            background: {bg_color};
        }}
        ::-webkit-scrollbar-thumb {{
            background: {surface};
            border-radius: 4px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: {accent_blue};
        }}

        .query-category-tag {{
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            font-weight: 700;
            color: {accent_cyan};
            margin-bottom: 6px;
        }}
    </style>
    """
