# Smug-Commander 📸

A powerful, modern CLI tool for managing your SmugMug account directly from the terminal. Organize, move, delete, and download your photos with ease.

## Features

- **🔐 Secure Auth**: Easy OAuth 1.0a authentication flow.
- **📂 Album Management**: List, create, and browse albums.
- **📁 Folder Support**: Organize your albums into folders.
- **🚀 Bulk Operations**: Move or delete multiple photos at once using ranges (e.g., `1-5`) or lists (`1,3,5`).
- **📤 Upload/Download**: Transfer images between your local machine and SmugMug.
- **🔍 Search**: Find photos by filename or caption across your account.
- **✨ Beautiful UI**: Clean, formatted terminal output powered by `rich`.

## Installation

### Prerequisites

- Python 3.10+
- A SmugMug Developer API Key (Get it [here](https://api.smugmug.com/api/developer/apply))

### Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/YOUR_USERNAME/Smug-Commander.git
   cd Smug-Commander
   ```

2. **Install dependencies**:
   ```bash
   pip install -e .
   ```

3. **Configure Environment**:
   Copy the example env file and add your API Key and Secret:
   ```bash
   cp .env.example .env
   # Edit .env with your SMUGMUG_API_KEY and SMUGMUG_API_SECRET
   ```

## Usage

### Authentication
Connect your account:
```bash
smug login
```

### Basic Commands
- `smug whoami`: Check which user is currently logged in.
- `smug albums`: List all albums and browse photos within them.
- `smug folders`: List your root folders.
- `smug search "query"`: Search for photos.

### Photo Operations
- `smug upload path/to/image.jpg`: Upload a local image to an album.
- `smug download`: Interactively select photos to download to your machine.
- `smug move-photo`: Bulk move photos between albums.
- `smug delete-photo`: Bulk delete photos (with confirmation).

### Creation Commands
- `smug create-album`: Create a new album.
- `smug create-folder`: Create a new folder.

## Development

The project is structured as follows:
- `smug_commander/main.py`: CLI entry point and command logic.
- `smug_commander/auth.py`: OAuth authentication handling.
- `setup.py`: Package configuration.

## License

MIT
