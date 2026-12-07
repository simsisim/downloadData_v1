import pandas as pd
from dataclasses import dataclass
from typing import Optional


@dataclass
class UserConfiguration:
    """
    Data class to hold all user configuration settings.
    """
    # Ticker data sources
    web_tickers_down: bool = True
    tw_tickers_down: bool = False  
    tw_universe_file: str = "tradingview_universe.csv"
    
    # Historical data collection
    yf_hist_data: bool = True
    yf_daily_data: bool = True
    yf_weekly_data: bool = True
    yf_monthly_data: bool = True
    tw_hist_data: bool = False
    tw_daily_data: bool = True
    tw_weekly_data: bool = False
    tw_monthly_data: bool = False
    tw_intraday_data: bool = False
    tw_intraday_file: str = "intraday_data.csv"
    tw_files_path: str = "data/tw_files"
    user_input_path: str = "user_input"

    # Financial data download
    fin_data_download: bool = True
    yf_fin_data: bool = True
    tw_fin_data: bool = False
    zacks_fin_data: bool = False
    fin_data_refresh_days: int = 7
    # Force a full refetch this many days after a ticker's last full fetch no
    # matter what (heals restatements / schema drift / a missed earnings date).
    fin_data_backstop_days: int = 120
    # Open the light/full refresh window this many days before a scheduled
    # earnings date (companies report early; estimated dates move).
    fin_data_earnings_buffer_days: int = 3
    fin_data_force_refresh: bool = False
    # CANSLIM O'Neil fundamental screen (runs in the fin-data processing stage).
    # See docus/CANSLIM_SCREEN_IMPLEMENTATION_PLAN.md. Values are computed
    # threshold-free at fetch time; the preset is applied here, and any
    # canslim_* override below that is left blank falls back to the preset.
    canslim_screen_enabled: bool = True
    canslim_preset: str = "classic"          # classic | aggressive | relaxed
    canslim_c_min_eps_yoy: float | None = None
    canslim_c_min_sales_yoy: float | None = None
    canslim_c_require_sales: bool | None = None
    canslim_a_min_cagr: float | None = None
    canslim_a_require_each_year_up: bool | None = None
    canslim_a_min_roe: float | None = None
    canslim_a_min_cashflow_ratio: float | None = None
    canslim_n_min_pct_from_high: float | None = None
    canslim_s_max_debt_equity: float | None = None
    canslim_i_min_inst: float | None = None
    canslim_i_max_inst: float | None = None
    canslim_min_support: int | None = None
    # Concurrent yfinance fetches per FinancialDataRetriever run - each ticker's
    # ~10s cost is almost entirely network wait, not CPU, so overlapping several
    # tickers gives a near-linear speedup (measured ~4x at 5 workers). 1 = old
    # fully-sequential behavior. Kept modest by default to limit rate-limit risk
    # at full-universe scale, which a small burst test can't fully rule out.
    fin_data_max_workers: int = 4

    # Financial data processing (charts, filters) - independent of download
    fin_data_process: bool = False
    fin_data_chart_top_n: int = 10
    fin_data_chart_max_peers: int = 4
    fin_data_chart_quarters: int = 8

    # General settings
    write_info_file: bool = False
    ticker_info_TW: bool = False
    ticker_info_TW_file: str = "tradingview_universe_bool.csv"
    ticker_info_YF: bool = False
    ticker_choice: str = "2"
    
    # Ticker group filenames
    ticker_filenames: dict = None

    # Fast batch downloader (YF_batch)
    yf_batch_data: bool = False
    yf_batch_ticker_choice: str = ""     # empty = use ticker_choice; set to override (0-9 or dash-separated)
    yf_batch_daily: bool = True
    yf_batch_weekly: bool = False
    yf_batch_monthly: bool = False
    yf_batch_universe: str = ""          # empty = use combined_tickers_{choice}.csv
    yf_batch_use_failed_file: bool = True
    yf_batch_output_path: str = "data/market_data_batch"
    yf_batch_daily_start_date: str = ""
    yf_batch_daily_end_date: str = "today"
    yf_batch_daily_period: str = "5d"
    yf_batch_weekly_start_date: str = ""
    yf_batch_weekly_end_date: str = "today"
    yf_batch_weekly_period: str = "1y"
    yf_batch_monthly_start_date: str = ""
    yf_batch_monthly_end_date: str = "today"
    yf_batch_monthly_period: str = "5y"


def parse_boolean(value: str) -> bool:
    """
    Parse string value to boolean.
    Accepts: TRUE, FALSE, true, false, 1, 0, yes, no
    """
    if isinstance(value, bool):
        return value
    
    value_str = str(value).strip().lower()
    return value_str in ['true', '1', 'yes', 'on']


def opt_float(value):
    """float, or None for a blank cell (used for optional threshold overrides)."""
    s = str(value).strip()
    return None if s == '' else float(s)


def opt_int(value):
    s = str(value).strip()
    return None if s == '' else int(float(s))


def opt_bool(value):
    """bool, or None for a blank cell."""
    s = str(value).strip()
    return None if s == '' else parse_boolean(s)


def _get_default_ticker_filenames() -> dict:
    """Get the default ticker filenames mapping."""
    return {
        0: 'tradingview_universe.csv',
        1: 'sp500_tickers.csv',
        2: 'nasdaq100_tickers.csv',
        3: 'nasdaq_all_tickers.csv',
        4: 'iwm1000_tickers.csv',
        5: 'indexes_tickers.csv',
        6: 'portofolio_tickers.csv',
        7: 'etf_tickers.csv',
        8: 'test_tickers.csv',
        9: 'ext_tickers.csv'
    }


def _read_ticker_filenames(file_path: str) -> dict:
    """
    Parse ticker group filenames from comment lines in the CSV file.
    
    Looks for lines in format: # N: Description,filename,
    where N is the group ID (0-9) and filename is the CSV filename.
    
    Returns dict mapping group_id -> filename
    """
    ticker_filenames = {}
    
    try:
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith('#') and ':' in line:
                    # Parse lines like: # 5: Index tickers only,indexes_tickers.csv,
                    parts = line.split(',')
                    if len(parts) >= 2:
                        # Extract the group ID from "# N: Description"
                        prefix_part = parts[0]  # "# 5: Index tickers only"
                        if ':' in prefix_part:
                            try:
                                # Split on ':' and get the part before it
                                before_colon = prefix_part.split(':')[0]  # "# 5"
                                # Extract the number
                                group_id = int(before_colon.replace('#', '').strip())
                                # Get the filename (second column)
                                filename = parts[1].strip()
                                if filename and 0 <= group_id <= 9:
                                    ticker_filenames[group_id] = filename
                            except (ValueError, IndexError):
                                continue  # Skip invalid lines
        
        # If no filenames found, use defaults
        if not ticker_filenames:
            ticker_filenames = _get_default_ticker_filenames()
            
    except FileNotFoundError:
        # Use defaults if file not found
        ticker_filenames = _get_default_ticker_filenames()
    
    return ticker_filenames


def read_user_data(file_path: str = 'user_input/user_data.csv') -> UserConfiguration:
    """
    Reads user configuration from the restructured CSV file.
    
    The new format uses key-value pairs with format:
    variable_name,value,description
    
    Returns UserConfiguration object with all settings.
    """
    try:
        # First, read ticker group filenames from comment lines
        ticker_filenames = _read_ticker_filenames(file_path)
        
        # Read CSV file, skipping comment lines that start with #
        df = pd.read_csv(file_path, comment='#', header=None, 
                        names=['variable', 'value', 'description'])
        
        # Remove rows where variable is NaN (empty lines, etc.)
        df = df.dropna(subset=['variable'])
        df['variable'] = df['variable'].str.strip()
        df['value'] = df['value'].fillna('').str.strip()
        
        # Create configuration object with defaults
        config = UserConfiguration()
        config.ticker_filenames = ticker_filenames
        
        # Parse each configuration variable
        config_map = {
            'WEB_tickers_down': ('web_tickers_down', parse_boolean),
            'TW_tickers_down': ('tw_tickers_down', parse_boolean),
            'TW_universe_file': ('tw_universe_file', str),
            'YF_hist_data': ('yf_hist_data', parse_boolean),
            'YF_daily_data': ('yf_daily_data', parse_boolean),
            'YF_weekly_data': ('yf_weekly_data', parse_boolean),
            'YF_monthly_data': ('yf_monthly_data', parse_boolean),
            'TW_hist_data': ('tw_hist_data', parse_boolean),
            'TW_daily_data': ('tw_daily_data', parse_boolean),
            'TW_weekly_data': ('tw_weekly_data', parse_boolean),
            'TW_monthly_data': ('tw_monthly_data', parse_boolean),
            'TW_intraday_data': ('tw_intraday_data', parse_boolean),
            'TW_intraday_file': ('tw_intraday_file', str),
            'TW_files_path': ('tw_files_path', str),
            'user_input_path': ('user_input_path', str),
            'fin_data_download': ('fin_data_download', parse_boolean),
            'YF_fin_data': ('yf_fin_data', parse_boolean),
            'TW_fin_data': ('tw_fin_data', parse_boolean),
            'Zacks_fin_data': ('zacks_fin_data', parse_boolean),
            'fin_data_refresh_days': ('fin_data_refresh_days', int),
            'fin_data_backstop_days': ('fin_data_backstop_days', int),
            'fin_data_earnings_buffer_days': ('fin_data_earnings_buffer_days', int),
            'fin_data_force_refresh': ('fin_data_force_refresh', parse_boolean),
            'canslim_screen_enabled': ('canslim_screen_enabled', parse_boolean),
            'canslim_preset': ('canslim_preset', str),
            'canslim_c_min_eps_yoy': ('canslim_c_min_eps_yoy', opt_float),
            'canslim_c_min_sales_yoy': ('canslim_c_min_sales_yoy', opt_float),
            'canslim_c_require_sales': ('canslim_c_require_sales', opt_bool),
            'canslim_a_min_cagr': ('canslim_a_min_cagr', opt_float),
            'canslim_a_require_each_year_up': ('canslim_a_require_each_year_up', opt_bool),
            'canslim_a_min_roe': ('canslim_a_min_roe', opt_float),
            'canslim_a_min_cashflow_ratio': ('canslim_a_min_cashflow_ratio', opt_float),
            'canslim_n_min_pct_from_high': ('canslim_n_min_pct_from_high', opt_float),
            'canslim_s_max_debt_equity': ('canslim_s_max_debt_equity', opt_float),
            'canslim_i_min_inst': ('canslim_i_min_inst', opt_float),
            'canslim_i_max_inst': ('canslim_i_max_inst', opt_float),
            'canslim_min_support': ('canslim_min_support', opt_int),
            'fin_data_max_workers': ('fin_data_max_workers', int),
            'fin_data_process': ('fin_data_process', parse_boolean),
            'fin_data_chart_top_n': ('fin_data_chart_top_n', int),
            'fin_data_chart_max_peers': ('fin_data_chart_max_peers', int),
            'fin_data_chart_quarters': ('fin_data_chart_quarters', int),
            'write_info_file': ('write_info_file', parse_boolean),
            'ticker_info_TW': ('ticker_info_TW', parse_boolean),
            'ticker_info_TW_file': ('ticker_info_TW_file', str),
            'ticker_info_YF': ('ticker_info_YF', parse_boolean),
            'ticker_choice': ('ticker_choice', str),
            'YF_batch_data': ('yf_batch_data', parse_boolean),
            'YF_batch_ticker_choice': ('yf_batch_ticker_choice', str),
            'YF_batch_daily': ('yf_batch_daily', parse_boolean),
            'YF_batch_weekly': ('yf_batch_weekly', parse_boolean),
            'YF_batch_monthly': ('yf_batch_monthly', parse_boolean),
            'YF_batch_universe': ('yf_batch_universe', str),
            'YF_batch_use_failed_file': ('yf_batch_use_failed_file', parse_boolean),
            'YF_batch_output_path': ('yf_batch_output_path', str),
            'YF_batch_daily_start_date': ('yf_batch_daily_start_date', str),
            'YF_batch_daily_end_date': ('yf_batch_daily_end_date', str),
            'YF_batch_daily_period': ('yf_batch_daily_period', str),
            'YF_batch_weekly_start_date': ('yf_batch_weekly_start_date', str),
            'YF_batch_weekly_end_date': ('yf_batch_weekly_end_date', str),
            'YF_batch_weekly_period': ('yf_batch_weekly_period', str),
            'YF_batch_monthly_start_date': ('yf_batch_monthly_start_date', str),
            'YF_batch_monthly_end_date': ('yf_batch_monthly_end_date', str),
            'YF_batch_monthly_period': ('yf_batch_monthly_period', str),
        }
        
        # Process each row in the dataframe
        for _, row in df.iterrows():
            variable = row['variable']
            value = row['value']
            
            if variable in config_map:
                attr_name, converter = config_map[variable]
                try:
                    converted_value = converter(value)
                    setattr(config, attr_name, converted_value)
                except (ValueError, TypeError) as e:
                    print(f"Warning: Invalid value '{value}' for {variable}. Using default. Error: {e}")
        
        # Validation for ticker_choice
        try:
            # Parse ticker choice to validate format
            group_ids = [int(id_str.strip()) for id_str in str(config.ticker_choice).split('-')]
            
            # Validate all group IDs are in range 0-9
            for group_id in group_ids:
                if not (0 <= group_id <= 9):
                    raise ValueError(f"Group ID {group_id} not in valid range 0-9")
                    
        except (ValueError, AttributeError):
            print(f"Warning: ticker_choice '{config.ticker_choice}' is invalid. Using default ('2').")
            config.ticker_choice = "2"
            
        return config

    except FileNotFoundError:
        print(f"Error: {file_path} not found. Using default configuration.")
        return UserConfiguration()

    except Exception as e:
        print(f"Error reading user data: {e}. Using default configuration.")
        return UserConfiguration()


def read_user_data_legacy() -> tuple:
    """
    Legacy function for backward compatibility.
    Returns (ticker_choice, write_info_file) tuple as expected by existing code.
    """
    config = read_user_data()
    return config.ticker_choice, config.write_info_file

