import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:ylpay/config/app_config.dart';

/// User model
class User {
  final int id;
  final String username;
  final String email;
  final String role;
  final bool isActive;
  final bool isVerified;
  final DateTime? createdAt;

  const User({
    required this.id,
    required this.username,
    required this.email,
    this.role = 'user',
    required this.isActive,
    required this.isVerified,
    this.createdAt,
  });

  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      id: json['id'] as int,
      username: json['username'] as String,
      email: json['email'] as String,
      role: json['role'] as String? ?? 'user',
      isActive: json['is_active'] as bool,
      isVerified: json['is_verified'] as bool,
      createdAt: json['created_at'] != null
          ? DateTime.parse(json['created_at'] as String)
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'username': username,
        'email': email,
        'role': role,
        'is_active': isActive,
        'is_verified': isVerified,
        'created_at': createdAt?.toIso8601String(),
      };

  bool hasRole(String role) => this.role == role;
  bool get isAdmin => role == 'admin';
  bool get isUser => role == 'user';
}

/// Auth state
class AuthState {
  final bool isLoggedIn;
  final User? user;
  final String? accessToken;
  final bool isLoading;

  const AuthState({
    this.isLoggedIn = false,
    this.user,
    this.accessToken,
    this.isLoading = false,
  });

  String? get authHeader => accessToken != null ? 'Bearer $accessToken' : null;

  AuthState copyWith({
    bool? isLoggedIn,
    User? user,
    String? accessToken,
    bool? isLoading,
  }) {
    return AuthState(
      isLoggedIn: isLoggedIn ?? this.isLoggedIn,
      user: user ?? this.user,
      accessToken: accessToken ?? this.accessToken,
      isLoading: isLoading ?? this.isLoading,
    );
  }
}

/// Auth notifier
class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier() : super(const AuthState()) {
    _initAuth();
  }

  Future<void> _initAuth() async {
    state = state.copyWith(isLoading: true);
    try {
      final prefs = await SharedPreferences.getInstance();
      final token = prefs.getString('access_token');
      final userJson = prefs.getString('user');

      if (token != null && userJson != null) {
        final userMap = jsonDecode(userJson) as Map<String, dynamic>;
        final user = User.fromJson(userMap);
        state = AuthState(
          isLoggedIn: true,
          user: user,
          accessToken: token,
          isLoading: false,
        );
      } else {
        state = const AuthState(isLoading: false);
      }
    } catch (e) {
      state = const AuthState(isLoading: false);
    }
  }

  Future<void> login(String username, String password) async {
    state = state.copyWith(isLoading: true);

    try {
      final dio = Dio();
      final response = await dio.post(
        '${AppConfig.apiBaseUrl}/auth/login',
        data: {'username': username, 'password': password},
        options: Options(contentType: 'application/x-www-form-urlencoded'),
      );

      if (response.statusCode == 200) {
        final data = response.data as Map<String, dynamic>;
        final accessToken = data['access_token'] as String;
        final userData = data['user'] as Map<String, dynamic>;

        final user = User.fromJson(userData);

        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('access_token', accessToken);
        await prefs.setString('user', jsonEncode(userData));

        await AppConfig.setTokens(accessToken, '');
        state = AuthState(
          isLoggedIn: true,
          user: user,
          accessToken: accessToken,
          isLoading: false,
        );
      } else {
        throw Exception('Login failed');
      }
    } catch (e) {
      state = state.copyWith(isLoading: false);
      rethrow;
    }
  }

  Future<void> register({
    required String username,
    required String email,
    required String password,
  }) async {
    state = state.copyWith(isLoading: true);

    try {
      final dio = Dio();
      final response = await dio.post(
        '${AppConfig.apiBaseUrl}/auth/register',
        data: {
          'username': username,
          'email': email,
          'password': password,
        },
      );

      if (response.statusCode == 201) {
        final data = response.data as Map<String, dynamic>;
        final accessToken = data['access_token'] as String;
        final userData = data['user'] as Map<String, dynamic>;

        final user = User.fromJson(userData);

        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('access_token', accessToken);
        await prefs.setString('user', jsonEncode(userData));

        await AppConfig.setTokens(accessToken, '');
        state = AuthState(
          isLoggedIn: true,
          user: user,
          accessToken: accessToken,
          isLoading: false,
        );
      } else {
        throw Exception('Registration failed');
      }
    } catch (e) {
      state = state.copyWith(isLoading: false);
      rethrow;
    }
  }

  Future<void> logout() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('access_token');
    await prefs.remove('user');
    await AppConfig.clearTokens();
    state = const AuthState();
  }

  Future<void> refreshUser() async {
    if (state.accessToken == null) return;

    try {
      final dio = Dio();
      dio.options.headers['Authorization'] = 'Bearer ${state.accessToken}';
      final response = await dio.get('${AppConfig.apiBaseUrl}/auth/me');

      if (response.statusCode == 200) {
        final userData = response.data as Map<String, dynamic>;
        final user = User.fromJson(userData);

        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('user', jsonEncode(userData));

        state = state.copyWith(user: user);
      }
    } catch (e) {
      // Token might be expired
      await logout();
    }
  }

}

/// Auth state provider
final authStateProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier();
});