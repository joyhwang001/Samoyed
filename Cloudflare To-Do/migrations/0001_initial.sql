CREATE TABLE IF NOT EXISTS to_do_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL COLLATE NOCASE,
    description TEXT,
    schedule_date TEXT NOT NULL,
    starting_time TEXT NOT NULL,
    ending_time TEXT NOT NULL,
    started INTEGER NOT NULL DEFAULT 0,
    finished INTEGER NOT NULL DEFAULT 0,
    UNIQUE (title, schedule_date, starting_time)
);

CREATE INDEX IF NOT EXISTS to_do_items_title
ON to_do_items (title COLLATE NOCASE);
