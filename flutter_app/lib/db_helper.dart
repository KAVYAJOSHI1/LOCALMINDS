import 'package:sqflite/sqflite.dart';
import 'package:path/path.dart';

class DatabaseHelper {
  static final DatabaseHelper _instance = DatabaseHelper._internal();
  static Database? _database;

  factory DatabaseHelper() {
    return _instance;
  }

  DatabaseHelper._internal();

  Future<Database> get database async {
    if (_database != null) return _database!;
    _database = await _initDatabase();
    return _database!;
  }

  Future<Database> _initDatabase() async {
    final dbPath = await getDatabasesPath();
    final path = join(dbPath, 'localminds_journal.db');

    return await openDatabase(
      path,
      version: 1,
      onCreate: _onCreate,
    );
  }

  Future<void> _onCreate(Database db, int version) async {
    // Session Table: Groups messages into a "Journal Entry"
    await db.execute('''
      CREATE TABLE sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        created_at TEXT
      )
    ''');

    // Messages Table: The actual chat content
    await db.execute('''
      CREATE TABLE messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        role TEXT,
        content TEXT,
        timestamp TEXT,
        FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
      )
    ''');
    
    // FTS Table for Smarter Search (Offline RAG)
    // using fts4 which is standard on Android
    await db.execute('''
      CREATE VIRTUAL TABLE messages_fts USING fts4(content, tokenize=simple)
    ''');
  }

  // --- Session Operations ---

  Future<int> createSession(String title) async {
    final db = await database;
    return await db.insert('sessions', {
      'title': title,
      'created_at': DateTime.now().toIso8601String(),
    });
  }

  Future<List<Map<String, dynamic>>> getSessions() async {
    final db = await database;
    return await db.query('sessions', orderBy: 'created_at DESC');
  }
  
  Future<void> updateSessionTitle(int id, String newTitle) async {
      final db = await database;
      await db.update(
          'sessions',
          {'title': newTitle},
          where: 'id = ?',
          whereArgs: [id],
      );
  }

  Future<void> deleteSession(int id) async {
    final db = await database;
    await db.delete('sessions', where: 'id = ?', whereArgs: [id]);
    await db.delete('messages', where: 'session_id = ?', whereArgs: [id]);
  }

  // --- Message Operations ---

  Future<int> insertMessage(int sessionId, String role, String content) async {
    final db = await database;
    
    // 1. Insert into main table
    int id = await db.insert('messages', {
      'session_id': sessionId,
      'role': role,
      'content': content,
      'timestamp': DateTime.now().toIso8601String(),
    });
    
    // 2. Insert into FTS table (Only user content needs to be reachable)
    if (role == 'user') {
      await db.insert('messages_fts', {'content': content});
    }
    
    return id;
  }

  Future<List<Map<String, dynamic>>> getMessages(int sessionId) async {
    final db = await database;
    return await db.query(
      'messages',
      where: 'session_id = ?',
      orderBy: 'timestamp ASC',
    );
  }

  /// Get recent messages for context window (Short-term memory)
  Future<List<Map<String, dynamic>>> getRecentMessages(int sessionId, int limit) async {
    final db = await database;
    // Get last N messages, but we need them in ascending order for the chat context
    final List<Map<String, dynamic>> maps = await db.query(
      'messages',
      where: 'session_id = ?',
      orderBy: 'timestamp DESC', // Get latest first
      limit: limit,
    );
    // Reverse to get chronological order [Old -> New]
    return maps.reversed.toList();
  }

  /// Search across all sessions for relevant memories (Long-term memory / RAG)
  /// Search across all sessions for relevant memories (Long-term memory / RAG)
  /// Uses SQLite FTS (Full Text Search) for web-quality relevance ranking offline.
  Future<List<String>> searchMessages(String query, {int limit = 5}) async {
    final db = await database;
    
    // Cleanup query for FTS syntax (remove special chars)
    final cleanQuery = query.replaceAll(RegExp(r'[^\w\s]'), '');
    if (cleanQuery.trim().isEmpty) return [];

    // FTS MATCH query
    // We want to find rows where content matches the query tokens.
    // Note: FTS4 doesn't have 'rank' column by default in standard builds usually, 
    // but just the MATCH constraint provides much better filtering than LIKE.
    // If exact "BM25" isn't available, standard FTS match is still superior.
    
    // Construct simple phrase query or AND query
    // e.g. "my name" -> "my name"
    
    try {
        final List<Map<String, dynamic>> maps = await db.rawQuery(
            "SELECT content FROM messages_fts WHERE content MATCH ? LIMIT ?",
            [cleanQuery, limit]
        );
        
        return maps.map((m) => m['content'] as String).toSet().toList();
    } catch (e) {
        // Fallback to old LIKE search if FTS fails (e.g. table doesn't exist yet on old install)
        print("FTS Error (fallback): $e");
        return _legacySearch(query, limit: limit);
    }
  }

  Future<List<String>> _legacySearch(String query, {int limit = 5}) async {
    final db = await database;
    final keywords = query.split(' ').where((w) => w.length > 3).take(3).toList();
    if (keywords.isEmpty) return [];
    String whereClause = keywords.map((_) => "content LIKE ?").join(" OR ");
    final maps = await db.query(
      'messages',
      columns: ['content'],
      where: "role = 'user' AND ($whereClause)", 
      orderBy: 'timestamp DESC',
      limit: 10,
    );
    final results = maps.map((m) => m['content'] as String).toSet().toList();
    return results.length > limit ? results.sublist(0, limit) : results;
  }

  /// Get messages from the *last active session* to provide context for "Wake Up" logic.
  Future<List<Map<String, dynamic>>> getLastSessionMessages(int limit) async {
    final db = await database;
    
    // 1. Find the most recent session ID
    final List<Map<String, dynamic>> sessions = await db.query(
      'sessions',
      orderBy: 'created_at DESC',
      limit: 1,
    );
    
    if (sessions.isEmpty) return [];
    
    final int lastSessionId = sessions.first['id'] as int;
    
    // 2. Get the last N messages from that session
    return await getRecentMessages(lastSessionId, limit);
  }
}
