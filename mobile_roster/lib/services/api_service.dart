import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiService {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://silvercloud.example.com/api/v1',
  );

  Future<Map<String, dynamic>> verifyEmployee({
    required String tcNo,
    required String cihazId,
  }) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/mobil-app/verify-employee'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'tc_no': tcNo, 'cihaz_id': cihazId}),
    );
    return _parseResponse(resp);
  }

  Future<Map<String, dynamic>> getEmployeeStatus({
    required String tcNo,
    required String cihazId,
  }) async {
    final uri = Uri.parse('$baseUrl/mobil-app/employee-status').replace(
      queryParameters: {'tc_no': tcNo, 'cihaz_id': cihazId},
    );
    final resp = await http.get(uri);
    return _parseResponse(resp);
  }

  Future<Map<String, dynamic>> reassignEmployee({
    required String newTcNo,
    required String cihazId,
  }) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/mobil-app/reassign-employee'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'new_tc_no': newTcNo, 'cihaz_id': cihazId}),
    );
    return _parseResponse(resp);
  }

  Future<Map<String, dynamic>> submitLocationCheck({
    required String tcNo,
    required String cihazId,
    required String requestId,
    required double enlem,
    required double boylam,
    required double konumDogruluguM,
    required String istemciZamani,
    required String platform,
  }) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/mobil-app/location-check'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'tc_no': tcNo,
        'cihaz_id': cihazId,
        'request_id': requestId,
        'enlem': enlem,
        'boylam': boylam,
        'konum_dogrulugu_m': konumDogruluguM,
        'istemci_zamani': istemciZamani,
        'platform': platform,
      }),
    );
    return _parseResponse(resp);
  }

  Map<String, dynamic> _parseResponse(http.Response resp) {
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    data['_status_code'] = resp.statusCode;
    return data;
  }
}
