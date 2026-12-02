"""
Index Generator — Creates a consolidated index.html for multi-sector reports.

This module generates a master index page that:
1. Shows a summary table of all stocks across all sectors
2. Provides links to individual sector reports
3. Displays key KPIs for quick comparison
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


def generate_sector_index(
    reports_dir: str,
    output_dir: str = "results",
) -> str:
    """
    Generate an index.html that consolidates all sector reports.
    
    Args:
        reports_dir: Directory containing sector report folders (e.g., 'banking-report/', 'technology-report/')
        output_dir: Directory to save the index.html
    
    Returns:
        Path to the generated index.html
    """
    reports_dir = Path(reports_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Collect all sector data
    sectors_data = []
    all_stocks = []
    
    # Sector emoji mapping
    sector_emojis = {
        'banking': '🏦',
        'technology': '💻',
        'plantation': '🌴',
        'property': '🏠',
        'healthcare': '🏥',
        'consumer': '🛒',
        'industrials': '🏭',
        'construction': '🏗️',
        'energy': '⛽',
        'utilities': '⚡',
        'reit': '🏢',
        'telecommunications': '📡',
        'transportation': '🚚',
    }
    
    # Scan for sector report directories
    for item in sorted(reports_dir.iterdir()):
        if item.is_dir() and '-report' in item.name:
            sector_name = item.name.replace('-report', '')
            emoji = sector_emojis.get(sector_name, '📊')
            
            # Find HTML and CSV files
            html_files = list(item.glob('*.html'))
            csv_files = list(item.glob('*.csv'))
            
            sector_info = {
                'name': sector_name,
                'display_name': f"{emoji} {sector_name.title()}",
                'emoji': emoji,
                'html_file': html_files[0].name if html_files else None,
                'html_path': f"{item.name}/{html_files[0].name}" if html_files else None,
                'csv_file': csv_files[0].name if csv_files else None,
                'stocks': [],
                'ready_count': 0,
                'early_count': 0,
                'watchlist_count': 0,
                'reject_count': 0,
            }
            
            # Parse CSV for stock data
            if csv_files:
                stocks = _parse_csv(csv_files[0])
                sector_info['stocks'] = stocks
                sector_info['ready_count'] = len([s for s in stocks if s.get('classification') == 'READY TO BUY'])
                sector_info['early_count'] = len([s for s in stocks if s.get('classification') == 'EARLY RE-RATING'])
                sector_info['watchlist_count'] = len([s for s in stocks if s.get('classification') == 'WATCHLIST'])
                sector_info['reject_count'] = len([s for s in stocks if s.get('classification') == 'REJECT'])
                
                # Add sector to each stock and add to all_stocks
                for stock in stocks:
                    stock['sector'] = sector_name
                    stock['sector_display'] = sector_info['display_name']
                    stock['sector_report'] = sector_info['html_path']
                    all_stocks.append(stock)
            
            sectors_data.append(sector_info)
    
    # Sort all stocks by total score descending
    all_stocks.sort(key=lambda x: x.get('total_score', 0), reverse=True)
    
    # Generate HTML
    html = _generate_index_html(sectors_data, all_stocks)
    
    # Save
    index_path = output_dir / "index.html"
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html)
    
    return str(index_path)


def _parse_csv(csv_path: Path) -> list[dict]:
    """Parse a screener CSV file into stock data."""
    stocks = []
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        if len(lines) < 2:
            return stocks
        
        # Parse header
        header = lines[0].strip().split(',')
        
        # Map column names
        col_map = {}
        for i, col in enumerate(header):
            col_lower = col.lower().strip()
            if 'ticker' in col_lower:
                col_map['ticker'] = i
            elif 'name' in col_lower:
                col_map['name'] = i
            elif 'price' in col_lower:
                col_map['price'] = i
            elif 'fund' in col_lower and 'score' in col_lower:
                col_map['fund_score'] = i
            elif 'tech' in col_lower and 'score' in col_lower:
                col_map['tech_score'] = i
            elif 'total' in col_lower and 'score' in col_lower:
                col_map['total_score'] = i
            elif 'class' in col_lower:
                col_map['classification'] = i
            elif 'pe' in col_lower and 'ratio' not in col_lower:
                col_map['pe'] = i
            elif 'roe' in col_lower:
                col_map['roe'] = i
            elif 'div' in col_lower and 'yield' in col_lower:
                col_map['div_yield'] = i
            elif 'rsi' in col_lower:
                col_map['rsi'] = i
            elif 'week' in col_lower and 'return' in col_lower:
                col_map['week_return'] = i
            elif 'month' in col_lower and 'return' in col_lower:
                col_map['month_return'] = i
        
        # Parse data rows
        for line in lines[1:]:
            if not line.strip():
                continue
            
            # Handle CSV with quoted fields
            values = _parse_csv_line(line)
            
            stock = {}
            for key, idx in col_map.items():
                if idx < len(values):
                    val = values[idx].strip()
                    
                    # Clean up values
                    if key in ['price', 'pe', 'roe', 'div_yield', 'rsi', 'week_return', 'month_return']:
                        # Remove RM, %, x suffixes
                        val = val.replace('RM', '').replace('%', '').replace('x', '').strip()
                        try:
                            stock[key] = float(val) if val and val != 'N/A' else None
                        except ValueError:
                            stock[key] = None
                    elif key in ['fund_score', 'tech_score', 'total_score']:
                        # Handle "52/65" format
                        if '/' in val:
                            try:
                                stock[key] = int(val.split('/')[0])
                            except ValueError:
                                stock[key] = 0
                        else:
                            try:
                                stock[key] = int(val) if val else 0
                            except ValueError:
                                stock[key] = 0
                    else:
                        stock[key] = val
            
            if stock.get('ticker'):
                stocks.append(stock)
    
    except Exception as e:
        print(f"Warning: Error parsing {csv_path}: {e}")
    
    return stocks


def _parse_csv_line(line: str) -> list[str]:
    """Parse a CSV line handling quoted fields."""
    values = []
    current = ""
    in_quotes = False
    
    for char in line:
        if char == '"':
            in_quotes = not in_quotes
        elif char == ',' and not in_quotes:
            values.append(current)
            current = ""
        else:
            current += char
    
    values.append(current.strip())
    return values


def _generate_index_html(sectors: list[dict], all_stocks: list[dict]) -> str:
    """Generate the index HTML page."""
    ts = datetime.now()
    
    # Count totals
    total_stocks = len(all_stocks)
    ready_total = len([s for s in all_stocks if s.get('classification') == 'READY TO BUY'])
    early_total = len([s for s in all_stocks if s.get('classification') == 'EARLY RE-RATING'])
    watchlist_total = len([s for s in all_stocks if s.get('classification') == 'WATCHLIST'])
    
    # Top picks (Ready to Buy + Early Re-Rating)
    top_picks = [s for s in all_stocks if s.get('classification') in ['READY TO BUY', 'EARLY RE-RATING']][:20]
    
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bursa Malaysia Sector Screener - {ts.strftime("%Y-%m-%d")}</title>
    <style>
        :root {{
            --bg-primary: #0f172a;
            --bg-secondary: #1e293b;
            --bg-tertiary: #334155;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --border: #475569;
            --green: #22c55e;
            --yellow: #eab308;
            --blue: #3b82f6;
            --red: #ef4444;
            --purple: #8b5cf6;
        }}
        
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
            padding: 20px;
        }}
        
        .container {{ max-width: 1400px; margin: 0 auto; }}
        
        header {{
            text-align: center;
            padding: 40px 20px;
            background: linear-gradient(135deg, var(--bg-secondary) 0%, #1a2744 100%);
            border-radius: 20px;
            margin-bottom: 30px;
        }}
        
        h1 {{ font-size: 2.5rem; margin-bottom: 10px; }}
        .subtitle {{ color: var(--text-secondary); font-size: 1.1rem; }}
        
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .summary-card {{
            background: var(--bg-secondary);
            border-radius: 16px;
            padding: 25px;
            text-align: center;
        }}
        
        .summary-card .number {{
            font-size: 2.5rem;
            font-weight: 700;
        }}
        
        .summary-card .label {{
            color: var(--text-secondary);
            font-size: 0.9rem;
            margin-top: 5px;
        }}
        
        .section {{
            background: var(--bg-secondary);
            border-radius: 16px;
            padding: 25px;
            margin-bottom: 25px;
        }}
        
        .section-title {{
            font-size: 1.4rem;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 1px solid var(--border);
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        /* Sector Grid */
        .sector-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 15px;
        }}
        
        .sector-card {{
            background: var(--bg-tertiary);
            border-radius: 12px;
            padding: 20px;
            transition: transform 0.2s, box-shadow 0.2s;
            cursor: pointer;
            text-decoration: none;
            color: inherit;
            display: block;
        }}
        
        .sector-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }}
        
        .sector-card .sector-name {{
            font-size: 1.3rem;
            font-weight: 600;
            margin-bottom: 15px;
        }}
        
        .sector-card .sector-stats {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }}
        
        .sector-card .stat {{
            text-align: center;
            padding: 8px;
            background: var(--bg-secondary);
            border-radius: 8px;
        }}
        
        .sector-card .stat-value {{
            font-size: 1.2rem;
            font-weight: 700;
        }}
        
        .sector-card .stat-label {{
            font-size: 0.75rem;
            color: var(--text-muted);
        }}
        
        /* Stock Table */
        .stock-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        
        .stock-table th {{
            background: var(--bg-tertiary);
            padding: 12px;
            text-align: left;
            font-weight: 600;
            font-size: 0.85rem;
            color: var(--text-secondary);
            position: sticky;
            top: 0;
        }}
        
        .stock-table td {{
            padding: 12px;
            border-bottom: 1px solid var(--border);
            font-size: 0.9rem;
        }}
        
        .stock-table tr:hover {{
            background: var(--bg-tertiary);
        }}
        
        .stock-table a {{
            color: var(--blue);
            text-decoration: none;
        }}
        
        .stock-table a:hover {{
            text-decoration: underline;
        }}
        
        .badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 0.75rem;
            font-weight: 600;
        }}
        
        .badge-ready {{ background: var(--green); color: #000; }}
        .badge-early {{ background: var(--yellow); color: #000; }}
        .badge-watchlist {{ background: var(--blue); color: #fff; }}
        .badge-reject {{ background: var(--red); color: #fff; }}
        
        .text-green {{ color: var(--green); }}
        .text-red {{ color: var(--red); }}
        .text-muted {{ color: var(--text-muted); }}
        
        .search-box {{
            width: 100%;
            padding: 12px 20px;
            border: 2px solid var(--border);
            border-radius: 10px;
            background: var(--bg-tertiary);
            color: var(--text-primary);
            font-size: 1rem;
            margin-bottom: 20px;
        }}
        
        .search-box:focus {{
            outline: none;
            border-color: var(--blue);
        }}
        
        footer {{
            text-align: center;
            padding: 30px;
            color: var(--text-muted);
            font-size: 0.85rem;
        }}
        
        /* Tab navigation */
        .tabs {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}
        
        .tab {{
            padding: 10px 20px;
            background: var(--bg-tertiary);
            border: none;
            border-radius: 8px;
            color: var(--text-secondary);
            cursor: pointer;
            font-size: 0.9rem;
            transition: all 0.2s;
        }}
        
        .tab:hover {{
            background: var(--border);
        }}
        
        .tab.active {{
            background: var(--blue);
            color: white;
        }}
        
        .tab-content {{
            display: none;
        }}
        
        .tab-content.active {{
            display: block;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📊 Bursa Malaysia Sector Screener</h1>
            <div class="subtitle">Multi-Sector Analysis Report • {ts.strftime("%Y-%m-%d %H:%M")}</div>
        </header>
        
        <!-- Summary Cards -->
        <div class="summary-cards">
            <div class="summary-card">
                <div class="number">{total_stocks}</div>
                <div class="label">Total Stocks Scanned</div>
            </div>
            <div class="summary-card">
                <div class="number text-green">{ready_total}</div>
                <div class="label">🟢 Ready to Buy</div>
            </div>
            <div class="summary-card">
                <div class="number" style="color: var(--yellow)">{early_total}</div>
                <div class="label">🟡 Early Re-Rating</div>
            </div>
            <div class="summary-card">
                <div class="number" style="color: var(--blue)">{watchlist_total}</div>
                <div class="label">🔵 Watchlist</div>
            </div>
            <div class="summary-card">
                <div class="number">{len(sectors)}</div>
                <div class="label">Sectors Analyzed</div>
            </div>
        </div>
        
        <!-- Tabs -->
        <div class="tabs">
            <button class="tab active" onclick="showTab('top-picks')">🏆 Top Picks ({len(top_picks)})</button>
            <button class="tab" onclick="showTab('all-stocks')">📋 All Stocks ({total_stocks})</button>
            <button class="tab" onclick="showTab('sectors')">📁 By Sector</button>
        </div>
        
        <!-- Top Picks Tab -->
        <div id="top-picks" class="tab-content active">
            <div class="section">
                <div class="section-title">🏆 Top Picks Across All Sectors</div>
                <p style="color: var(--text-secondary); margin-bottom: 15px;">
                    Stocks classified as "Ready to Buy" or "Early Re-Rating" sorted by total score.
                </p>
                {_generate_stock_table(top_picks, show_sector=True)}
            </div>
        </div>
        
        <!-- All Stocks Tab -->
        <div id="all-stocks" class="tab-content">
            <div class="section">
                <div class="section-title">📋 All Stocks Summary</div>
                <input type="text" class="search-box" id="stockSearch" placeholder="🔍 Search by ticker or name..." onkeyup="filterStocks()">
                {_generate_stock_table(all_stocks, show_sector=True, table_id='allStocksTable')}
            </div>
        </div>
        
        <!-- Sectors Tab -->
        <div id="sectors" class="tab-content">
            <div class="section">
                <div class="section-title">📁 Sector Reports</div>
                <p style="color: var(--text-secondary); margin-bottom: 20px;">
                    Click on a sector to view the detailed report.
                </p>
                <div class="sector-grid">
                    {_generate_sector_cards(sectors)}
                </div>
            </div>
        </div>
        
        <footer>
            <p>Generated by Be Richer Stock Screener</p>
            <p>{ts.strftime("%Y-%m-%d %H:%M")}</p>
            <p style="margin-top: 10px;">⚠️ This is not financial advice. Always do your own research.</p>
        </footer>
    </div>
    
    <script>
        function showTab(tabId) {{
            // Hide all tabs
            document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
            document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
            
            // Show selected tab
            document.getElementById(tabId).classList.add('active');
            event.target.classList.add('active');
        }}
        
        function filterStocks() {{
            const filter = document.getElementById('stockSearch').value.toUpperCase();
            const table = document.getElementById('allStocksTable');
            const rows = table.getElementsByTagName('tr');
            
            for (let i = 1; i < rows.length; i++) {{
                const ticker = rows[i].getElementsByTagName('td')[0];
                const name = rows[i].getElementsByTagName('td')[1];
                
                if (ticker && name) {{
                    const tickerText = ticker.textContent || ticker.innerText;
                    const nameText = name.textContent || name.innerText;
                    
                    if (tickerText.toUpperCase().indexOf(filter) > -1 || nameText.toUpperCase().indexOf(filter) > -1) {{
                        rows[i].style.display = '';
                    }} else {{
                        rows[i].style.display = 'none';
                    }}
                }}
            }}
        }}
    </script>
</body>
</html>
'''
    
    return html


def _generate_stock_table(stocks: list[dict], show_sector: bool = False, table_id: str = '') -> str:
    """Generate HTML table for stocks."""
    if not stocks:
        return '<p style="color: var(--text-muted);">No stocks found.</p>'
    
    id_attr = f'id="{table_id}"' if table_id else ''
    
    html = f'''
    <div style="overflow-x: auto;">
        <table class="stock-table" {id_attr}>
            <thead>
                <tr>
                    <th>Ticker</th>
                    <th>Name</th>
                    {'<th>Sector</th>' if show_sector else ''}
                    <th>Price</th>
                    <th>Fund</th>
                    <th>Tech</th>
                    <th>Total</th>
                    <th>Class</th>
                    <th>PE</th>
                    <th>ROE</th>
                    <th>Div%</th>
                    <th>RSI</th>
                    <th>Week%</th>
                </tr>
            </thead>
            <tbody>
    '''
    
    for stock in stocks:
        cls = stock.get('classification', 'N/A')
        badge_class = {
            'READY TO BUY': 'badge-ready',
            'EARLY RE-RATING': 'badge-early',
            'WATCHLIST': 'badge-watchlist',
            'REJECT': 'badge-reject',
        }.get(cls, '')
        
        # Format week return with color
        week_ret = stock.get('week_return')
        if week_ret is not None:
            week_class = 'text-green' if week_ret > 0 else 'text-red' if week_ret < 0 else ''
            week_str = f'<span class="{week_class}">{week_ret:+.1f}%</span>'
        else:
            week_str = 'N/A'
        
        # Format other values
        price = f"RM {stock.get('price', 0):.2f}" if stock.get('price') else 'N/A'
        pe = f"{stock.get('pe', 0):.1f}" if stock.get('pe') else 'N/A'
        roe = f"{stock.get('roe', 0):.1f}%" if stock.get('roe') else 'N/A'
        div_yield = f"{stock.get('div_yield', 0):.1f}%" if stock.get('div_yield') else 'N/A'
        rsi = f"{stock.get('rsi', 0):.0f}" if stock.get('rsi') else 'N/A'
        
        sector_link = stock.get('sector_report', '')
        
        html += f'''
            <tr>
                <td><strong>{stock.get('ticker', 'N/A')}</strong></td>
                <td>{stock.get('name', 'N/A')[:30]}</td>
                {'<td><a href="' + sector_link + '">' + stock.get('sector_display', 'N/A') + '</a></td>' if show_sector else ''}
                <td>{price}</td>
                <td>{stock.get('fund_score', 0)}</td>
                <td>{stock.get('tech_score', 0)}</td>
                <td><strong>{stock.get('total_score', 0)}</strong></td>
                <td><span class="badge {badge_class}">{cls}</span></td>
                <td>{pe}</td>
                <td>{roe}</td>
                <td>{div_yield}</td>
                <td>{rsi}</td>
                <td>{week_str}</td>
            </tr>
        '''
    
    html += '''
            </tbody>
        </table>
    </div>
    '''
    
    return html


def _generate_sector_cards(sectors: list[dict]) -> str:
    """Generate sector card grid."""
    html = ''
    
    for sector in sectors:
        if not sector.get('html_path'):
            continue
        
        html += f'''
        <a href="{sector['html_path']}" class="sector-card">
            <div class="sector-name">{sector['display_name']}</div>
            <div class="sector-stats">
                <div class="stat">
                    <div class="stat-value text-green">{sector['ready_count']}</div>
                    <div class="stat-label">Ready</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color: var(--yellow)">{sector['early_count']}</div>
                    <div class="stat-label">Early</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color: var(--blue)">{sector['watchlist_count']}</div>
                    <div class="stat-label">Watch</div>
                </div>
                <div class="stat">
                    <div class="stat-value">{len(sector['stocks'])}</div>
                    <div class="stat-label">Total</div>
                </div>
            </div>
        </a>
        '''
    
    return html


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python -m bursa_screener.index_generator <reports_dir> [output_dir]")
        sys.exit(1)
    
    reports_dir = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "results"
    
    index_path = generate_sector_index(reports_dir, output_dir)
    print(f"Generated index: {index_path}")
