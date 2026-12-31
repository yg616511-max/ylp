import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:pretty_dio_logger/pretty_dio_logger.dart';

import 'package:ylpay/config/app_config.dart';
import 'package:ylpay/core/auth/auth_provider.dart';

/// Dio provider with interceptors
final dioProvider = Provider<Dio>((ref) {
  final dio = Dio(
    BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 30),
      sendTimeout: const Duration(seconds: 15),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
    ),
  );

  // Request interceptor for auth
  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) {
        final authState = ref.read(authStateProvider);
        if (authState.authHeader != null) {
          options.headers['Authorization'] = authState.authHeader;
        }
        handler.next(options);
      },
      onError: (error, handler) async {
        // Handle 401 - token expired
        if (error.response?.statusCode == 401) {
          final authNotifier = ref.read(authStateProvider.notifier);
          await authNotifier.refreshUser();
          // Retry request with new token
          final newAuthState = ref.read(authStateProvider);
          if (newAuthState.authHeader != null) {
            error.requestOptions.headers['Authorization'] = newAuthState.authHeader;
            final response = await dio.fetch(error.requestOptions);
            return handler.resolve(response);
          }
        }
        handler.next(error);
      },
    ),
  );

  // Logging interceptor (debug only)
  dio.interceptors.add(
    PrettyDioLogger(
      requestHeader: true,
      requestBody: true,
      responseHeader: false,
      responseBody: true,
      error: true,
      compact: true,
      maxWidth: 120,
    ),
  );

  return dio;
});

/// API error class
class ApiError implements Exception {
  final int statusCode;
  final String message;
  final Map<String, dynamic>? details;

  const ApiError({
    required this.statusCode,
    required this.message,
    this.details,
  });

  factory ApiError.fromDioError(DioException error) {
    if (error.response != null) {
      final data = error.response!.data;
      String message = 'Request failed';
      Map<String, dynamic>? details;

      if (data is Map<String, dynamic>) {
        message = data['detail'] as String? ?? data['message'] as String? ?? message;
        details = data;
      }

      return ApiError(
        statusCode: error.response!.statusCode ?? 0,
        message: message,
        details: details,
      );
    } else if (error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.receiveTimeout ||
        error.type == DioExceptionType.sendTimeout) {
      return const ApiError(
        statusCode: 408,
        message: 'Connection timeout. Please check your network.',
      );
    } else if (error.type == DioExceptionType.connectionError) {
      return const ApiError(
        statusCode: 0,
        message: 'Network error. Please check your connection.',
      );
    } else {
      return ApiError(
        statusCode: 0,
        message: error.message ?? 'Unknown error occurred',
      );
    }
  }

  @override
  String toString() => 'ApiError($statusCode): $message';
}

/// Base API service
abstract class BaseApiService {
  final Dio dio;

  BaseApiService(this.dio);

  Future<T> get<T>(String path, {Map<String, dynamic>? queryParams, T Function(dynamic)? parser}) async {
    try {
      final response = await dio.get(path, queryParameters: queryParams);
      return parser?.call(response.data) ?? response.data as T;
    } on DioException catch (e) {
      throw ApiError.fromDioError(e);
    }
  }

  Future<T> post<T>(String path, {dynamic data, Map<String, dynamic>? queryParams, T Function(dynamic)? parser}) async {
    try {
      final response = await dio.post(path, data: data, queryParameters: queryParams);
      return parser?.call(response.data) ?? response.data as T;
    } on DioException catch (e) {
      throw ApiError.fromDioError(e);
    }
  }

  Future<T> put<T>(String path, {dynamic data, Map<String, dynamic>? queryParams, T Function(dynamic)? parser}) async {
    try {
      final response = await dio.put(path, data: data, queryParameters: queryParams);
      return parser?.call(response.data) ?? response.data as T;
    } on DioException catch (e) {
      throw ApiError.fromDioError(e);
    }
  }

  Future<T> patch<T>(String path, {dynamic data, Map<String, dynamic>? queryParams, T Function(dynamic)? parser}) async {
    try {
      final response = await dio.patch(path, data: data, queryParameters: queryParams);
      return parser?.call(response.data) ?? response.data as T;
    } on DioException catch (e) {
      throw ApiError.fromDioError(e);
    }
  }

  Future<void> delete(String path, {Map<String, dynamic>? queryParams}) async {
    try {
      await dio.delete(path, queryParameters: queryParams);
    } on DioException catch (e) {
      throw ApiError.fromDioError(e);
    }
  }
}