import 'package:shared_preferences/shared_preferences.dart';

class AppConfig {
  static const String _baseUrlKey = 'api_base_url';
  static const String _defaultBaseUrl = 'http://10.0.2.2:8000'; // Android emulator localhost

  static String _baseUrl = _defaultBaseUrl;
  static String _accessToken = '';
  static String _refreshToken = '';

  static String get baseUrl => _baseUrl;
  static String get accessToken => _accessToken;
  static String get refreshToken => _refreshToken;

  static Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    _baseUrl = prefs.getString(_baseUrlKey) ?? _defaultBaseUrl;
    _accessToken = prefs.getString('access_token') ?? '';
    _refreshToken = prefs.getString('refresh_token') ?? '';
  }

  static Future<void> setBaseUrl(String url) async {
    _baseUrl = url;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_baseUrlKey, url);
  }

  static Future<void> setTokens(String access, String refresh) async {
    _accessToken = access;
    _refreshToken = refresh;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('access_token', access);
    await prefs.setString('refresh_token', refresh);
  }

  static Future<void> clearTokens() async {
    _accessToken = '';
    _refreshToken = '';
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('access_token');
    await prefs.remove('refresh_token');
  }

  static String get apiBaseUrl => '$_baseUrl/api/v1';
  static String get wsBaseUrl => _baseUrl.replaceFirst('http', 'ws');
}