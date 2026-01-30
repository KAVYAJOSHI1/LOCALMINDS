import 'dart:io';
import 'package:mediapipe_genai/mediapipe_genai.dart';
import 'package:path_provider/path_provider.dart';

class LLMService {
  LlmInferenceEngine? _engine;
  final String modelPath; // Expects .bin

  LLMService({this.modelPath = '/data/local/tmp/llm/model.bin'});

  Future<void> initialize() async {
    final file = File(modelPath);
    if (!await file.exists()) {
      throw Exception("Model file not found at $modelPath. Ensure you select the correct .bin file.");
    }

    try {
      final directory = await getApplicationCacheDirectory();
      
      final options = LlmInferenceOptions.cpu(
        modelPath: modelPath,
        cacheDir: directory.path,
        maxTokens: 512,  // Slightly increased
        temperature: 0.7,
        topK: 40,
        randomSeed: 42
      );
      
      _engine = LlmInferenceEngine(options);
      print("MediaPipe Engine Initialized (CPU).");
    } catch (e) {
      throw Exception("Failed to initialize MediaPipe Engine: $e");
    }
  }

  Stream<String> generateResponse(String prompt) async* {
    if (_engine == null) {
      throw Exception("Model not initialized.");
    }

    try {
      print("Starting MediaPipe generation for: $prompt");
      // MediaPipe stream API
      final stream = _engine!.generateResponse(prompt);
      
      await for (final chunk in stream) {
        yield chunk;
      }
      print("Generation complete.");
    } catch (e) {
      print("Error during generation: $e");
      yield " [System Error: $e] ";
    }
  }

  void dispose() {
    _engine?.dispose(); // Correct dispose method for MediaPipe
  }
}
