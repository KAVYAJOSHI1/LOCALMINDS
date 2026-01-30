
import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:file_picker/file_picker.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:intl/intl.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'llm_service.dart';
import 'db_helper.dart';
import 'api_service.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  final DatabaseHelper _dbHelper = DatabaseHelper();
  
  List<Map<String, String>> _messages = [];
  
  // Services
  LLMService? _llmService;
  final ApiService _apiService = ApiService();
  
  bool _isLoading = false;
  bool _isModelLoaded = false; // For Offline Mode
  bool _isServerConnected = false; // For Server Mode
  bool _useServerMode = false; // Toggle
  
  String? _loadingError;
  String? _modelPath;
  String _serverIp = "http://192.168.1.XX:5000";
  
  dynamic _currentSessionId; // Changed from int? to dynamic to support String UUIDs from Server
  List<Map<String, dynamic>> _sessions = [];

  // Theme Colors
  final Color _primaryColor = const Color(0xFFBB86FC);
  final Color _secondaryColor = const Color(0xFF03DAC6);
  final Color _bgColor = const Color(0xFF121212);
  final Color _surfaceColor = const Color(0xFF1E1E1E);

  @override
  void initState() {
    super.initState();
    _loadSettings();
    _loadSessions();
  }

  Future<void> _loadSettings() async {
    final prefs = await SharedPreferences.getInstance();
    
    // Load Mode
    setState(() {
      _useServerMode = prefs.getBool('use_server_mode') ?? false;
      _serverIp = prefs.getString('server_ip') ?? "http://192.168.1.XX:5000";
    });
    
    _apiService.updateUrl(_serverIp);

    if (_useServerMode) {
      _checkServerConnection();
    } else {
      // Load Offline Model Path
      final path = prefs.getString('model_path');
      if (path != null) {
        _initializeModel(path);
      }
    }
  }
  
  Future<void> _checkServerConnection() async {
    setState(() => _isLoading = true);
    bool connected = await _apiService.checkConnection();
    setState(() {
      _isServerConnected = connected;
      _isLoading = false;
      if (!connected) _loadingError = "Could not connect to $_serverIp";
      _isServerConnected = connected;
      _isLoading = false;
      if (!connected) _loadingError = "Could not connect to $_serverIp";
      else {
          _loadingError = null;
          // Proactive Check (LocalMinds 2.0)
          _checkForProactiveGreeting();
      }
    });
  }

  Future<void> _checkForProactiveGreeting() async {
    if (_useServerMode) {
       // --- SERVER MODE (New Logic) ---
       // 1. Get History (Last session)
       final sessions = await _apiService.getSessions();
       if (sessions.isEmpty) return;
       
       final lastSessionId = sessions[0]['id'];
       final msgs = await _apiService.getMessages(lastSessionId.toString());
       if (msgs.isEmpty) return;
       
       // 2. Construct Hidden Prompt
       final recent = msgs.length > 5 ? msgs.sublist(msgs.length - 5) : msgs;
       final historyBlock = recent.map((m) => "${m['role']}: ${m['content']}").join("\n");
       
       final hiddenPrompt = """SYSTEM_INJECTION: Analyze the following conversation history from the user's previous session.
HISTORY:
$historyBlock

INSTRUCTION:  
If the user mentioned an UPCOMING event (like a hackathon, exam, meeting, date, etc.), assume it is happening TODAY.
Generate a short, warm, supportive, and CASUAL greeting to start the new session. 
Explicitly mention the event and wish them luck.
If NO event was mentioned, output exactly "NO_EVENT".
Do NOT output "NO_EVENT" if you generated a greeting.
""";

       // 3. Send to Server (Session ID null to be stateless/hidden)
       // We use generateResponse stream but just take first result
       try {
           final stream = _apiService.generateResponse(hiddenPrompt, null); 
           await for (final chunk in stream) {
               if (chunk.contains("NO_EVENT") && chunk.length < 20) return; // Strict NO_EVENT
               String clean = chunk.replaceFirst("NO_EVENT", "").trim();
               if (clean.isNotEmpty) {
                   setState(() {
                       _messages.add({"role": "assistant", "content": clean});
                   });
               }
               return; // Just take first valid chunk/response
           }
       } catch (e) {
           print("Proactive Check Failed: $e");
       }
       
    } else {
       // --- OFFLINE MODE (Existing Logic) ---
       // Ask Server for pending events (Deprecated in V2 but keeping for legacy offline logic if valid)
       // Actually, let's keep the _checkOfflineProactiveGreeting strictly for offline mode
       _checkOfflineProactiveGreeting();
    }
  }

  Future<void> _sendHiddenSystemPrompt(String prompt) async {
      // Logic similar to _sendMessage but does NOT add user prompt to UI
      setState(() {
          _messages.add({"role": "assistant", "content": "..."}); // Placeholder
      });
      _scrollToBottom();
      
      String responseText = "";
      try {
         final stream = _apiService.generateResponse(prompt, _currentSessionId);
         await for (final chunk in stream) {
            if (mounted) {
              setState(() {
                 responseText = chunk; 
                 _messages.last["content"] = responseText;
              });
            }
         }
         await _saveMessage("assistant", responseText);
      } catch (e) {
         setState(() => _messages.last["content"] = "Error getting proactive greeting: $e");
      }
  }

  Future<void> _toggleMode(bool useServer) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool('use_server_mode', useServer);
    setState(() {
      _useServerMode = useServer;
      _loadingError = null;
    });
    
    if (useServer) {
       _checkServerConnection();
    } else {
      if (_modelPath != null) _initializeModel(_modelPath!);
    }
  }
  
  Future<void> _saveServerIp(String ip) async {
    if (!ip.startsWith("http")) ip = "http://$ip";
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('server_ip', ip);
    setState(() {
      _serverIp = ip;
    });
    _apiService.updateUrl(ip);
    _checkServerConnection();
  }

  Future<void> _loadSessions() async {
    if (_useServerMode) {
        final sessions = await _apiService.getSessions();
        setState(() {
            _sessions = List<Map<String, dynamic>>.from(sessions);
        });
    } else {
        final sessions = await _dbHelper.getSessions();
        setState(() {
            _sessions = sessions;
        });
    }
  }

  Future<void> _pickModel() async {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Requesting Storage Permission...")));
    var status = await Permission.storage.request();
    if (status.isPermanentlyDenied) {
        openAppSettings();
        return;
    }

    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Opening File Picker...")));
    FilePickerResult? result = await FilePicker.platform.pickFiles(
      dialogTitle: 'Select your LLM Model (.bin)',
    );

    if (result != null && result.files.single.path != null) {
      final path = result.files.single.path!;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("File Selected: $path")));
      
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('model_path', path);
      _initializeModel(path);
    } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("No file selected.")));
    }
  }

  Future<void> _initializeModel(String path) async {
    setState(() => _isLoading = true);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Initializing Model... Overlay starting.")));
    
    // Give the UI a chance to render the loading spinner before the heavy blocking operation
    await Future.delayed(const Duration(milliseconds: 1000)); // Increased to 1s for visibility

    _llmService?.dispose();

    try {
      _llmService = LLMService(modelPath: path);
      await _llmService!.initialize();
      setState(() {
        _isModelLoaded = true;
        _isLoading = false;
        _modelPath = path;
        _loadingError = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Model Successfully Loaded!")));
      
      // Try to generate a proactive greeting based on previous context
      _checkOfflineProactiveGreeting();
      _createNewSession(); 
    } catch (e) {
      setState(() {
        _isLoading = false;
        _isModelLoaded = false;
        _loadingError = "Failed to load model: $e";
      });
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(backgroundColor: Colors.red, content: Text("Error: $e")));
    }
  }

  Future<void> _checkOfflineProactiveGreeting() async {
     // 1. Get context from the LAST session
     final lastMessages = await _dbHelper.getLastSessionMessages(5);
     if (lastMessages.isEmpty) return;

     // 2. Construct a hidden prompt
     String historyBlock = lastMessages.map((m) => "${m['role']}: ${m['content']}").join("\n");
     String hiddenPrompt = """
SYSTEM: Analyze the following conversation history from the user's previous session.
HISTORY:
$historyBlock

INSTRUCTION:  
If the user mentioned an UPCOMING event (like a hackathon, exam, meeting, date, etc.), assume it is happening TODAY.
Generate a short, warm, supportive, and CASUAL greeting to start the new session. 
Explicitly mention the event and wish them luck.
If NO event was mentioned, output exactly "NO_EVENT".

EXAMPLES:
- History: "I have a math test tomorrow." -> Output: "Hey! Good luck with the math test today! You're going to crush it."
- History: "I'm sad." -> Output: "NO_EVENT"
""";

     print("Checking for Proactive Event...");
     try {
         final stream = _llmService!.generateResponse(hiddenPrompt);
         String result = "";
         await for (final chunk in stream) {
            result += chunk;
         }
         
         if (!result.contains("NO_EVENT") && result.trim().isNotEmpty) {
             print("Proactive Greeting Generated: $result");
             // Add this as the FIRST message of the new session (which will be created by _saveMessage)
             await _saveMessage("assistant", result.trim());
             setState(() {
                 _messages.add({"role": "assistant", "content": result.trim()});
             });
         } else {
             print("No active event found.");
         }
     } catch (e) {
         print("Proactive Check Failed: $e");
         // Fail silently, don't block app start
     }
  }

  Future<void> _createNewSession() async {
    if (_messages.isEmpty && _currentSessionId != null) return;

    setState(() {
      _messages = [];
      _currentSessionId = null; 
    });
  }

  Future<void> _loadSession(dynamic sessionId) async {
    if (_useServerMode) {
        final msgs = await _apiService.getMessages(sessionId.toString());
        setState(() {
            _currentSessionId = sessionId;
            _messages = msgs.map((m) => {
                "role": m['role'] as String,
                "content": m['content'] as String
            }).toList();
        });
    } else {
        final messages = await _dbHelper.getMessages(sessionId as int);
        setState(() {
          _currentSessionId = sessionId;
          _messages = messages.map((m) => {
            "role": m['role'] as String,
            "content": m['content'] as String,
          }).toList();
        });
    }
    Navigator.pop(context); 
  }

  Future<void> _saveMessage(String role, String content) async {
    if (_currentSessionId == null) {
        String title = content.length > 30 ? "${content.substring(0, 30)}..." : content;
        _currentSessionId = await _dbHelper.createSession(title);
        _loadSessions(); 
    }
    await _dbHelper.insertMessage(_currentSessionId!, role, content);
  }

  void _sendMessage() async {
    final text = _controller.text.trim();
    bool ready = _useServerMode ? _isServerConnected : _isModelLoaded;
    if (text.isEmpty || !ready) return;

    _controller.clear();
    setState(() {
      _messages.add({"role": "user", "content": text});
      _messages.add({"role": "assistant", "content": "Thinking..."}); 
      _isLoading = true;
    });
    _scrollToBottom();
    
    await _saveMessage("user", text);

    String responseText = "";
    try {
      
      if (_useServerMode) {
         // --- SERVER MODE (Python RAG) ---
         // If no session, create one first or let the chat endpoint create it?
         // Our api/chat endpoint expects a session_id. If null/missing, it might error or create temp.
         // Let's create it explicitly to be safe and update UI list.
         if (_currentSessionId == null) {
             final sess = await _apiService.createSessionV2(text.length > 20 ? text.substring(0,20) : text);
             if (sess != null) {
                 _currentSessionId = sess['id'];
                 _loadSessions(); // Refresh list to show new chat
             }
         }
         
         final stream = _apiService.generateResponse(text, _currentSessionId);
         await for (final chunk in stream) {
            if (mounted) {
              setState(() {
                 // Server replies with full text usually (unless stream enabled later)
                 // But our ApiService yields full text.
                 responseText = chunk; 
                 _messages.last["content"] = responseText;
              });
            }
         }
      } else {
          // --- OFFLINE MODE (Local RAG) ---
          final history = await _dbHelper.getRecentMessages(_currentSessionId!, 10);
          String historyBlock = history.map((m) => "${m['role']}: ${m['content']}").join("\n");
          final memories = await _dbHelper.searchMessages(text);
          
          String systemInstruction = """
SYSTEM INSTRUCTIONS:
You are "LocalMinds", the user's supportive, best friend. 
- Personality: Casual, empathetic, enthusiastic, and encouraging.
- Tone: Use emojis occasionally, be brief but warm. Never be robotic.
- Memory: Use the 'RELEVANT MEMORIES' to recall past details (names, projects, feelings).
- Goal: Make the user feel heard and supported.
""";

          if (memories.isNotEmpty) {
              systemInstruction += "\nRELEVANT MEMORIES:\n${memories.join('\n')}\n";
          }
          
          String finalPrompt = "$systemInstruction\n\nCONVERSATION HISTORY:\n$historyBlock\n\nUser: $text\nAssistant:";
          
          final stream = _llmService!.generateResponse(finalPrompt);
          await for (final chunk in stream) {
            if (mounted) {
              setState(() {
                responseText += chunk;
                _messages.last["content"] = responseText;
              });
              _scrollToBottom();
            }
          }
      }
      
      if (!_messages.last["content"]!.startsWith("Error:")) {
          await _saveMessage("assistant", responseText);
      }
      
    } catch (e) {
       setState(() => _messages.last["content"] = "Error: $e");
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  void dispose() {
    _llmService?.dispose();
    super.dispose();
  }
  
  void _showServerIpDialog() {
    final ipController = TextEditingController(text: _serverIp);
    showDialog(
      context: context, 
      builder: (context) => AlertDialog(
        backgroundColor: _surfaceColor,
        title: Text("Connect to PC Server", style: GoogleFonts.outfit(color: Colors.white)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text("Enter your PC's Local IP Address (e.g. 192.168.1.5:5000)", style: TextStyle(color: Colors.white70, fontSize: 12)),
            SizedBox(height: 10),
            TextField(
              controller: ipController,
              style: TextStyle(color: Colors.white),
              decoration: InputDecoration(
                filled: true,
                fillColor: Colors.black26,
                border: OutlineInputBorder(),
                hintText: "http://192.168.1.X:5000",
                hintStyle: TextStyle(color: Colors.white24)
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            child: Text("Cancel"),
            onPressed: () => Navigator.pop(context),
          ),
          ElevatedButton(
            child: Text("Connect"),
            onPressed: () {
               _saveServerIp(ipController.text);
               Navigator.pop(context);
            },
          )
        ],
      )
    );
  }

  @override
  Widget build(BuildContext context) {
    bool ready = _useServerMode ? _isServerConnected : _isModelLoaded;
    
    return Scaffold(
      backgroundColor: _bgColor,
      drawer: _buildDrawer(),
      appBar: AppBar(
        elevation: 0,
        backgroundColor: Colors.transparent,
        title: Text("LocalMinds", style: GoogleFonts.outfit(fontWeight: FontWeight.bold)),
        actions: [
          _buildStatusIndicator(ready),
        ],
      ),
      body: Stack(
        children: [
          Column(
            children: [
                if (_loadingError != null) _buildErrorBanner(),
                if (_useServerMode) 
                     Container(
                       width: double.infinity,
                       color: Colors.blue.withOpacity(0.1),
                       padding: EdgeInsets.symmetric(vertical: 4),
                       child: Center(child: Text("Connected to Brain Server", style: TextStyle(color: Colors.blue, fontSize: 10))),
                     ),
                
                Expanded(
                  child: _messages.isEmpty 
                   ? _buildEmptyState(ready) 
                   : _buildChatList(),
                ),
                _buildInputArea(ready),
            ],
          ),
          // Overlay for Model Loading (Critical Fix)
          if (_isLoading && !_isModelLoaded && !_useServerMode)
            _buildLoadingOverlay(),
        ],
      ),
    );
  }

  Widget _buildLoadingOverlay() {
      return Container(
          color: Colors.black.withOpacity(0.85), // High contrast overlay
          width: double.infinity,
          height: double.infinity,
          child: Center(
            child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                    SizedBox(
                        width: 60, height: 60,
                        child: CircularProgressIndicator(
                            valueColor: AlwaysStoppedAnimation<Color>(_secondaryColor),
                            strokeWidth: 6,
                        ),
                    ),
                    const SizedBox(height: 30),
                    Text("Loading AI Model...", 
                        style: GoogleFonts.outfit(color: Colors.white, fontSize: 22, fontWeight: FontWeight.bold)
                    ),
                    const SizedBox(height: 10),
                    Text("(Please wait, initializing brain...)", 
                        style: GoogleFonts.outfit(color: Colors.white54, fontSize: 14)
                    ),
                ]
            )
          )
      );
  }

  Widget _buildDrawer() {
    return Drawer(
      backgroundColor: _surfaceColor,
      child: Column(
        children: [
          DrawerHeader(
            decoration: BoxDecoration(
              gradient: LinearGradient(colors: [_primaryColor, Colors.deepPurple]),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                 const Icon(Icons.psychology, color: Colors.white, size: 40),
                 const SizedBox(height: 10),
                 Text("LocalMinds", style: GoogleFonts.outfit(color: Colors.white, fontSize: 24, fontWeight: FontWeight.bold)),
                 Text("Offline AI Journal", style: GoogleFonts.outfit(color: Colors.white70, fontSize: 12)),
              ],
            ),
          ),
          SwitchListTile(
            title: Text("PC Server Mode", style: GoogleFonts.outfit(color: Colors.white)),
            subtitle: Text("Use powerful Python RAG", style: TextStyle(color: Colors.white38, fontSize: 10)),
            value: _useServerMode,
            activeColor: _secondaryColor,
            onChanged: (val) => _toggleMode(val),
          ),
          if (_useServerMode)
            ListTile(
               leading: Icon(Icons.wifi, color: Colors.blueAccent),
               title: Text("Server IP", style: TextStyle(color: Colors.white70)),
               subtitle: Text(_serverIp, style: TextStyle(color: Colors.white30, fontSize: 10)),
               onTap: () {
                   Navigator.pop(context);
                   _showServerIpDialog();
               },
            ),
          
          Divider(color: Colors.white24),
          
          ListTile(
            leading: const Icon(Icons.add, color: Colors.greenAccent),
            title: Text("New Entry", style: GoogleFonts.outfit(color: Colors.white)),
            onTap: () {
                _createNewSession();
                Navigator.pop(context);
            },
          ),
          Expanded(
            child: ListView.builder(
              itemCount: _sessions.length,
              itemBuilder: (context, index) {
                final session = _sessions[index];
                return ListTile(
                  title: Text(
                      session['title'] ?? "Untitled", 
                      maxLines: 1, 
                      overflow: TextOverflow.ellipsis,
                      style: GoogleFonts.outfit(color: Colors.white70)
                  ),
                  onTap: () => _loadSession(session['id']),
                  trailing: IconButton(
                    icon: Icon(Icons.delete, color: Colors.grey[700], size: 16),
                    onPressed: () async {
                        if (_useServerMode) {
                            await _apiService.deleteSession(session['id'].toString());
                        } else {
                            await _dbHelper.deleteSession(session['id']);
                        }
                        _loadSessions();
                        if (_currentSessionId == session['id']) {
                            _createNewSession();
                        }
                    },
                  ),
                );
              },
            ),
          ),
          const Divider(color: Colors.white24),
          if (!_useServerMode)
            ListTile(
              leading: Icon(Icons.folder_open, color: _secondaryColor),
              title: const Text("Select Offline Model", style: TextStyle(color: Colors.white)),
              onTap: () {
                  Navigator.pop(context);
                  _pickModel();
              },
            ), 
        ],
      ),
    );
  }

  Widget _buildStatusIndicator(bool ready) {
    return Container(
        margin: const EdgeInsets.only(right: 16),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(
          color: ready ? Colors.green.withOpacity(0.1) : Colors.red.withOpacity(0.1),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: ready ? Colors.green : Colors.red, width: 0.5
          )
        ),
        child: Row(
          children: [
            Icon(ready ? Icons.check_circle : Icons.circle, 
                 size: 10, color: ready ? Colors.green : Colors.red),
            const SizedBox(width: 6),
            Text(ready ? "READY" : "OFFLINE", 
                style: GoogleFonts.outfit(fontSize: 10, color: Colors.white)),
          ],
        ),
    );
  }

  Widget _buildEmptyState(bool ready) {
     if (_isLoading && !_isModelLoaded && !_useServerMode) {
        return Center(
            child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                    CircularProgressIndicator(color: _secondaryColor),
                    const SizedBox(height: 20),
                    Text("Loading AI Model...", style: GoogleFonts.outfit(color: Colors.white, fontSize: 18)),
                    Text("(Ensure you selected a valid .bin file)", style: GoogleFonts.outfit(color: Colors.white38, fontSize: 12)),
                ]
            )
        );
     }
     return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.auto_awesome, size: 60, color: Colors.white10).animate().fade().scale(),
            const SizedBox(height: 20),
            Text(
               ready ? "Start Writing..." : (_useServerMode ? "Connecting..." : "Select a Model"),
               style: GoogleFonts.outfit(color: Colors.white24, fontSize: 20),
            ),
            if (!ready && !_useServerMode)
                Padding(
                  padding: const EdgeInsets.only(top: 20),
                  child: ElevatedButton(
                    onPressed: _pickModel,
                    style: ElevatedButton.styleFrom(
                        backgroundColor: _primaryColor,
                        foregroundColor: Colors.white,
                    ),
                    child: const Text("Load Brain"),
                  ),
                ),
            if (!ready && _useServerMode)
                 Padding(
                  padding: const EdgeInsets.only(top: 20),
                  child: ElevatedButton(
                    onPressed: _showServerIpDialog,
                    style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.blue,
                        foregroundColor: Colors.white,
                    ),
                    child: const Text("Configure IP"),
                  ),
                )
          ],
        ),
     );
  }

  Widget _buildChatList() {
    return ListView.builder(
        controller: _scrollController,
        padding: const EdgeInsets.all(16),
        itemCount: _messages.length,
        itemBuilder: (context, index) {
            final msg = _messages[index];
            final isUser = msg["role"] == "user";
            return Align(
              alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
              child: Container(
                  constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.85),
                  margin: const EdgeInsets.only(bottom: 16),
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                      color: isUser ? _primaryColor.withOpacity(0.8) : _surfaceColor,
                      borderRadius: BorderRadius.only(
                          topLeft: const Radius.circular(24),
                          topRight: const Radius.circular(24),
                          bottomLeft: isUser ? const Radius.circular(24) : Radius.zero,
                          bottomRight: isUser ? Radius.zero : const Radius.circular(24),
                      ),
                  ),
                  child: isUser 
                    ? Text(msg["content"]!, style: GoogleFonts.outfit(color: Colors.white))
                    : MarkdownBody(
                        data: msg["content"]!,
                        styleSheet: MarkdownStyleSheet(
                            p: GoogleFonts.outfit(color: Colors.white70, height: 1.5),
                            code: GoogleFonts.firaCode(backgroundColor: Colors.black38, color: Colors.amber),
                        ),
                    ),
              ).animate().fade().slideY(begin: 0.1, end: 0, duration: 200.ms),
            );
        },
    );
  }

  Widget _buildInputArea(bool ready) {
      return Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
              color: _surfaceColor,
              borderRadius: const BorderRadius.vertical(top: Radius.circular(20)),
              boxShadow: [BoxShadow(color: Colors.black26, blurRadius: 10)]
          ),
          child: Row(
              children: [
                  Expanded(
                      child: TextField(
                          controller: _controller,
                          style: const TextStyle(color: Colors.white),
                          decoration: InputDecoration(
                              hintText: "Write something...",
                              hintStyle: TextStyle(color: Colors.white24),
                              border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(30),
                                  borderSide: BorderSide.none
                              ),
                              filled: true,
                              fillColor: Colors.black26,
                              contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                          ),
                          onSubmitted: (_) => _sendMessage(),
                      ),
                  ),
                  const SizedBox(width: 12),
                  FloatingActionButton.small(
                      onPressed: _isLoading || !ready ? null : _sendMessage,
                      backgroundColor: _isLoading ? Colors.grey : _secondaryColor,
                      child: _isLoading 
                        ? const CircularProgressIndicator(color: Colors.black, strokeWidth: 2)
                        : const Icon(Icons.send_rounded, color: Colors.black),
                  ),
              ],
          ),
      );
  }

  Widget _buildErrorBanner() {
      return Container(
          width: double.infinity,
          color: Colors.red.withOpacity(0.9),
          padding: const EdgeInsets.all(8),
          child: Text(
              _loadingError!, 
              textAlign: TextAlign.center, 
              style: const TextStyle(color: Colors.white, fontSize: 12)
          ),
      );
  }
}
