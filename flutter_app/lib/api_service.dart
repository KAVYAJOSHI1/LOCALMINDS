import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiService {
  String baseUrl;

  ApiService({this.baseUrl = "http://192.168.1.50:5000"}); // Default placeholder

  Future<bool> checkConnection() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/health')).timeout(const Duration(seconds: 3));
      return response.statusCode == 200;
    } catch (e) {
      print("API Check Failed: $e");
      return false;
    }
  }

  Stream<String> generateResponse(String prompt, int? sessionId) async* {
    try {
      final url = Uri.parse('$baseUrl/api/chat');
      // Note: The Python server does not currently support Streaming, it returns a single JSON object.
      // So we will yield the result once.
      
      final response = await http.post(
        url,
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({
          "message": prompt,
          "session_id": sessionId != null ? "session_$sessionId" : null
        }),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        yield data['response'] ?? "No response";
      } else {
        yield "Error: Server returned ${response.statusCode} - ${response.body}";
      }
    } catch (e) {
      yield "Connection Error: $e. \nMake sure your PC and Phone are on the same Wi-Fi and the IP is correct.";
    }
  }

  Future<List<dynamic>> getSessions() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/sessions')).timeout(const Duration(seconds: 5));
      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (e) {
      print("Get Sessions Failed: $e");
    }
    return [];
  }

  Future<int?> createSession(String title) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/sessions'),
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({"title": title}),
      );
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        // Handle "id" being string (UUID) or int
        // The backend uses UUID strings now. But the Flutter app uses int for sessions in SQLite.
        // We might need to change the Flutter app to support String IDs or just return it as dynamic.
        return null; // UUID string handling needs refactor in home_screen
      }
    } catch (e) {
      print("Create Session Failed: $e");
    }
    return null;
  }
  
  // New: specific method for UUID support
  Future<Map<String, dynamic>?> createSessionV2(String title) async {
      try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/sessions'),
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({"title": title}),
      );
      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (e) {
      print("Create Session v2 Failed: $e");
    }
    return null;
  }

  Future<List<dynamic>> getMessages(String sessionId) async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/sessions/$sessionId/messages')).timeout(const Duration(seconds: 5));
      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (e) {
      print("Get Messages Failed: $e");
    }
    return [];
  }

  Future<bool> deleteSession(String sessionId) async {
    try {
      final response = await http.delete(Uri.parse('$baseUrl/api/sessions/$sessionId'));
      return response.statusCode == 200;
    } catch (e) {
      print("Delete Session Failed: $e");
    }
    return false;
  }

  void updateUrl(String newUrl) {
    // Remove trailing slash if present
    if (newUrl.endsWith("/")) {
      baseUrl = newUrl.substring(0, newUrl.length - 1);
    } else {
      baseUrl = newUrl;
    }
  }
}
