import typer
from rich.console import Console
from .auth import authenticate, get_auth_session

app = typer.Typer()
console = Console()

@app.command()
def login():
    """ Authenticate with SmugMug """
    authenticate()

@app.command()
def whoami():
    """ Check the current authenticated user """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return
    
    # SmugMug API v2 uses JSON. We need to pass Accept header.
    response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    if response.status_code == 200:
        data = response.json()
        user = data.get("Response", {}).get("User", {})
        console.print(f"Logged in as: [green]{user.get('Name')} ({user.get('NickName')})[/green]")
    else:
        console.print(f"[red]Failed to fetch user info: {response.status_code}[/red]")

@app.command()
def albums():
    """ List all albums and select one to view photos """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # Get the authenticated user's albums
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    if user_response.status_code != 200:
        console.print("[red]Failed to fetch user info.[/red]")
        return
    
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    
    # Now fetch albums for this user
    albums_response = session.get(f"https://api.smugmug.com{user_uri}!albums", headers={"Accept": "application/json"})
    
    if albums_response.status_code == 200:
        albums_data = albums_response.json().get("Response", {}).get("Album", [])
        if not albums_data:
            console.print("No albums found.")
            return
        
        from rich.table import Table
        table = Table(title="Your SmugMug Albums")
        table.add_column("#", style="bold white")
        table.add_column("Title", style="cyan")
        table.add_column("URL Name", style="magenta")

        for idx, album in enumerate(albums_data, 1):
            table.add_row(str(idx), album.get("Name"), album.get("UrlName"))
        
        console.print(table)

        selection = typer.prompt("Select an album number to view photos (or 0 to exit)", type=int, default=0)
        
        if 0 < selection <= len(albums_data):
            selected_album = albums_data[selection - 1]
            list_photos(session, selected_album)
        elif selection != 0:
            console.print("[red]Invalid selection.[/red]")
    else:
        console.print(f"[red]Failed to fetch albums: {albums_response.status_code}[/red]")

@app.command()
def create_album(name: str = typer.Option(..., prompt="Enter the name for the new album")):
    """ Create a new album """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # Get user info to find the NickName or URI
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    if user_response.status_code != 200:
        console.print("[red]Failed to fetch user info.[/red]")
        return
    
    user_data = user_response.json()["Response"]["User"]
    user_uri = user_data["Uri"]

    # Prepare album data
    # UrlName should be alphanumeric (SmugMug will usually sanitize but we'll keep it simple)
    url_name = name.replace(" ", "-").lower()
    
    payload = {
        "Name": name,
        "UrlName": url_name,
        "Privacy": "Public"  # Defaulting to Public for now
    }

    # POST to create album
    response = session.post(
        f"https://api.smugmug.com{user_uri}!albums",
        json=payload,
        headers={"Accept": "application/json", "Content-Type": "application/json"}
    )

    if response.status_code in [200, 201]:
        album_info = response.json()["Response"]["Album"]
        console.print(f"[green]Successfully created album: {album_info.get('Name')}[/green]")
        console.print(f"URL: {album_info.get('WebUri')}")
    else:
        console.print(f"[red]Failed to create album: {response.status_code}[/red]")
        console.print(response.text)

@app.command()
def upload(file_path: str = typer.Argument(..., help="Path to the local image file")):
    """ Upload an image to an album """
    import os
    if not os.path.exists(file_path):
        console.print(f"[red]File not found: {file_path}[/red]")
        return

    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # List albums so user can pick target
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    albums_response = session.get(f"https://api.smugmug.com{user_uri}!albums", headers={"Accept": "application/json"})
    
    albums_data = albums_response.json().get("Response", {}).get("Album", [])
    if not albums_data:
        console.print("[yellow]No albums found to upload to. Create one first.[/yellow]")
        return

    from rich.table import Table
    table = Table(title="Select Destination Album")
    table.add_column("#", style="bold white")
    table.add_column("Title", style="cyan")
    for idx, album in enumerate(albums_data, 1):
        table.add_row(str(idx), album.get("Name"))
    console.print(table)

    selection = typer.prompt("Select album number", type=int)
    if not (0 < selection <= len(albums_data)):
        console.print("[red]Invalid selection.[/red]")
        return

    selected_album = albums_data[selection - 1]
    album_uri = selected_album.get("Uri")
    
    # SmugMug Upload API uses a different endpoint and requires specific headers
    # Endpoint: https://upload.smugmug.com/
    console.print(f"Uploading [bold]{file_path}[/bold] to [green]{selected_album.get('Name')}[/green]...")
    
    with open(file_path, 'rb') as f:
        headers = {
            "Accept": "application/json",
            "X-Smug-AlbumUri": album_uri,
            "X-Smug-FileName": os.path.basename(file_path),
            "X-Smug-ResponseType": "JSON",
            "X-Smug-Version": "v2"
        }
        # We use the existing OAuth session to handle signing
        response = session.post("https://upload.smugmug.com/", data=f, headers=headers)

    if response.status_code in [200, 201]:
        res_json = response.json()
        if res_json.get("stat") == "ok":
            console.print("[green]Upload successful![/green]")
        else:
            console.print(f"[red]Upload failed: {res_json.get('message')}[/red]")
    else:
        console.print(f"[red]Failed to upload: {response.status_code}[/red]")

@app.command()
def move_photo():
    """ Select one or more photos from an album and move them to another album """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # 1. Select Source Album
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    albums_response = session.get(f"https://api.smugmug.com{user_uri}!albums", headers={"Accept": "application/json"})
    albums_data = albums_response.json().get("Response", {}).get("Album", [])

    console.print("\n[bold]Step 1: Select Source Album[/bold]")
    for idx, album in enumerate(albums_data, 1):
        console.print(f"{idx}. {album.get('Name')}")
    
    src_idx = typer.prompt("Select source album number", type=int)
    if not (0 < src_idx <= len(albums_data)):
        console.print("[red]Invalid selection.[/red]")
        return
    
    src_album = albums_data[src_idx - 1]
    
    # 2. Select Photos
    images_response = session.get(f"https://api.smugmug.com{src_album.get('Uri')}!images", headers={"Accept": "application/json"})
    images_data = images_response.json().get("Response", {}).get("AlbumImage", [])
    if not images_data:
        console.print("[yellow]No photos in this album.[/yellow]")
        return

    console.print(f"\n[bold]Step 2: Select Photo(s) to Move from {src_album.get('Name')}[/bold]")
    for idx, img in enumerate(images_data, 1):
        console.print(f"{idx}. {img.get('FileName')} ({img.get('Caption') or 'No caption'})")
    
    selection_str = typer.prompt("Select photo numbers (e.g. 1,3,5 or 1-4)", type=str)
    
    # Parse multiple selections
    selected_indices = set()
    try:
        for part in selection_str.split(','):
            if '-' in part:
                start, end = map(int, part.split('-'))
                for i in range(start, end + 1):
                    selected_indices.add(i)
            else:
                selected_indices.add(int(part))
    except ValueError:
        console.print("[red]Invalid input format.[/red]")
        return

    valid_selected_images = []
    for idx in selected_indices:
        if 0 < idx <= len(images_data):
            valid_selected_images.append(images_data[idx - 1])
    
    if not valid_selected_images:
        console.print("[red]No valid photos selected.[/red]")
        return

    # 3. Select Destination Album
    console.print("\n[bold]Step 3: Select Destination Album[/bold]")
    for idx, album in enumerate(albums_data, 1):
        console.print(f"{idx}. {album.get('Name')}")
    
    dst_idx = typer.prompt("Select destination album number", type=int)
    if not (0 < dst_idx <= len(albums_data)):
        console.print("[red]Invalid selection.[/red]")
        return
    
    dst_album = albums_data[dst_idx - 1]

    # 4. Perform Moves
    with console.status(f"Moving {len(valid_selected_images)} photos...") as status:
        for img in valid_selected_images:
            image_uri = img.get("Uri")
            payload = {
                "Move": "true",
                "ImageUri": image_uri
            }
            
            move_response = session.post(
                f"https://api.smugmug.com{dst_album.get('Uri')}!images",
                json=payload,
                headers={"Accept": "application/json", "Content-Type": "application/json"}
            )

            if move_response.status_code in [200, 201]:
                console.print(f"[green]Moved: {img.get('FileName')}[/green]")
            else:
                console.print(f"[red]Failed to move {img.get('FileName')}: {move_response.status_code}[/red]")

    console.print("\n[bold green]Bulk move complete![/bold green]")

@app.command()
def delete_photo():
    """ Delete one or more photos from an album """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # 1. Select Album
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    albums_response = session.get(f"https://api.smugmug.com{user_uri}!albums", headers={"Accept": "application/json"})
    albums_data = albums_response.json().get("Response", {}).get("Album", [])

    console.print("\n[bold]Step 1: Select Album[/bold]")
    for idx, album in enumerate(albums_data, 1):
        console.print(f"{idx}. {album.get('Name')}")
    
    album_idx = typer.prompt("Select album number", type=int)
    if not (0 < album_idx <= len(albums_data)):
        console.print("[red]Invalid selection.[/red]")
        return
    
    selected_album = albums_data[album_idx - 1]

    # 2. Select Photos to Delete
    images_response = session.get(f"https://api.smugmug.com{selected_album.get('Uri')}!images", headers={"Accept": "application/json"})
    images_data = images_response.json().get("Response", {}).get("AlbumImage", [])
    if not images_data:
        console.print("[yellow]No photos in this album.[/yellow]")
        return

    console.print(f"\n[bold]Step 2: Select Photo(s) to Delete from {selected_album.get('Name')}[/bold]")
    for idx, img in enumerate(images_data, 1):
        console.print(f"{idx}. {img.get('FileName')} ({img.get('Caption') or 'No caption'})")
    
    selection_str = typer.prompt("Select photo numbers to DELETE (e.g. 1,3,5 or 1-4)", type=str)
    
    # Parse multiple selections
    selected_indices = set()
    try:
        for part in selection_str.split(','):
            if '-' in part:
                start, end = map(int, part.split('-'))
                for i in range(start, end + 1):
                    selected_indices.add(i)
            else:
                selected_indices.add(int(part))
    except ValueError:
        console.print("[red]Invalid input format.[/red]")
        return

    valid_selected_images = []
    for idx in selected_indices:
        if 0 < idx <= len(images_data):
            valid_selected_images.append(images_data[idx - 1])
    
    if not valid_selected_images:
        console.print("[red]No valid photos selected.[/red]")
        return

    confirm = typer.confirm(f"Are you sure you want to PERMANENTLY delete {len(valid_selected_images)} photos?")
    if not confirm:
        console.print("Deletion cancelled.")
        return

    # 3. Perform Deletion
    with console.status(f"Deleting {len(valid_selected_images)} photos...") as status:
        for img in valid_selected_images:
            image_uri = img.get("Uri")
            
            # DELETE request to the image URI
            del_response = session.delete(
                f"https://api.smugmug.com{image_uri}",
                headers={"Accept": "application/json"}
            )

            if del_response.status_code == 200:
                console.print(f"[green]Deleted: {img.get('FileName')}[/green]")
            else:
                console.print(f"[red]Failed to delete {img.get('FileName')}: {del_response.status_code}[/red]")

    console.print("\n[bold green]Bulk deletion complete![/bold green]")

@app.command()
def folders():
    """ List root folders """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    
    # Fetch root folders
    folders_response = session.get(f"https://api.smugmug.com{user_uri}!folders", headers={"Accept": "application/json"})
    
    if folders_response.status_code == 200:
        folders_data = folders_response.json().get("Response", {}).get("Folder", [])
        if not folders_data:
            console.print("No folders found.")
            return
        
        from rich.table import Table
        table = Table(title="Your SmugMug Folders")
        table.add_column("Name", style="cyan")
        table.add_column("URL Name", style="magenta")

        for folder in folders_data:
            table.add_row(folder.get("Name"), folder.get("UrlName"))
        
        console.print(table)
    else:
        console.print(f"[red]Failed to fetch folders: {folders_response.status_code}[/red]")

@app.command()
def create_folder(name: str = typer.Option(..., prompt="Enter the name for the new folder")):
    """ Create a new folder """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    
    url_name = name.replace(" ", "-").lower()
    
    payload = {
        "Name": name,
        "UrlName": url_name,
        "Privacy": "Public"
    }

    # POST to create folder at root level
    response = session.post(
        f"https://api.smugmug.com{user_uri}!folders",
        json=payload,
        headers={"Accept": "application/json", "Content-Type": "application/json"}
    )

    if response.status_code in [200, 201]:
        folder_info = response.json()["Response"]["Folder"]
        console.print(f"[green]Successfully created folder: {folder_info.get('Name')}[/green]")
    else:
        console.print(f"[red]Failed to create folder: {response.status_code}[/red]")
        console.print(response.text)

@app.command()
def search(query: str):
    """ Search for photos by text """
    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    console.print(f"Searching for '[bold]{query}[/bold]'...")
    
    # Using the node search endpoint or user search if available. 
    # SmugMug API v2 has a !imagesearch endpoint on the user.
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    
    # Search scope: user's images
    search_url = f"https://api.smugmug.com{user_uri}!imagesearch"
    
    params = {
        "Text": query,
        "Scope": "Me" # Search only my photos
    }
    
    response = session.get(search_url, params=params, headers={"Accept": "application/json"})
    
    if response.status_code == 200:
        images_data = response.json().get("Response", {}).get("Image", [])
        if not images_data:
            console.print("[yellow]No matches found.[/yellow]")
            return
        
        from rich.table import Table
        table = Table(title=f"Search Results: {query}")
        table.add_column("FileName", style="cyan")
        table.add_column("Caption", style="magenta")
        table.add_column("Album", style="dim")

        for img in images_data:
            # Note: The search result might not include Album info directly, 
            # we might need to fetch it or just show the image info.
            # For efficiency, we'll just show what we have.
            table.add_row(img.get("FileName"), img.get("Caption") or "")
        
        console.print(table)
    else:
        console.print(f"[red]Search failed: {response.status_code}[/red]")

@app.command()
def download(destination: str = typer.Option(".", help="Local directory to save photos")):
    """ Download photos from an album """
    import os
    if not os.path.exists(destination):
        os.makedirs(destination)

    session = get_auth_session()
    if not session:
        console.print("[red]Not authenticated. Run 'login' first.[/red]")
        return

    # 1. Select Album
    user_response = session.get("https://api.smugmug.com/api/v2!authuser", headers={"Accept": "application/json"})
    user_uri = user_response.json()["Response"]["User"]["Uri"]
    albums_response = session.get(f"https://api.smugmug.com{user_uri}!albums", headers={"Accept": "application/json"})
    albums_data = albums_response.json().get("Response", {}).get("Album", [])

    console.print("\n[bold]Step 1: Select Album to Download From[/bold]")
    for idx, album in enumerate(albums_data, 1):
        console.print(f"{idx}. {album.get('Name')}")
    
    album_idx = typer.prompt("Select album number", type=int)
    if not (0 < album_idx <= len(albums_data)):
        console.print("[red]Invalid selection.[/red]")
        return
    
    selected_album = albums_data[album_idx - 1]

    # 2. Select Photos
    images_response = session.get(f"https://api.smugmug.com{selected_album.get('Uri')}!images", headers={"Accept": "application/json"})
    images_data = images_response.json().get("Response", {}).get("AlbumImage", [])
    if not images_data:
        console.print("[yellow]No photos in this album.[/yellow]")
        return

    console.print(f"\n[bold]Step 2: Select Photo(s) to Download from {selected_album.get('Name')}[/bold]")
    for idx, img in enumerate(images_data, 1):
        console.print(f"{idx}. {img.get('FileName')} ({img.get('Caption') or 'No caption'})")
    
    selection_str = typer.prompt("Select photo numbers (e.g. 1,3,5 or 1-4) or 'all'", type=str)
    
    selected_indices = set()
    if selection_str.lower() == 'all':
        for i in range(1, len(images_data) + 1):
            selected_indices.add(i)
    else:
        try:
            for part in selection_str.split(','):
                if '-' in part:
                    start, end = map(int, part.split('-'))
                    for i in range(start, end + 1):
                        selected_indices.add(i)
                else:
                    selected_indices.add(int(part))
        except ValueError:
            console.print("[red]Invalid input format.[/red]")
            return

    valid_selected_images = []
    for idx in selected_indices:
        if 0 < idx <= len(images_data):
            valid_selected_images.append(images_data[idx - 1])
    
    if not valid_selected_images:
        console.print("[red]No valid photos selected.[/red]")
        return

    # 3. Perform Download
    with console.status(f"Downloading {len(valid_selected_images)} photos to {destination}...") as status:
        for img in valid_selected_images:
            # We need the download URL. Usually "ArchivedUri" or similar, 
            # but standard image sizes are in ImageSizes.
            # We'll fetch the LargestImage or Original if available.
            # The Image object has 'Uris' -> 'ImageSizes'.
            
            # Fetch image sizes
            sizes_response = session.get(f"https://api.smugmug.com{img.get('Uri')}!sizes", headers={"Accept": "application/json"})
            if sizes_response.status_code == 200:
                sizes = sizes_response.json().get("Response", {}).get("ImageSizes", {})
                download_url = sizes.get("LargestImageUrl") or sizes.get("OriginalImageUrl")
                
                if download_url:
                    local_filename = os.path.join(destination, img.get("FileName"))
                    
                    # Stream download
                    with session.get(download_url, stream=True) as r:
                        r.raise_for_status()
                        with open(local_filename, 'wb') as f:
                            for chunk in r.iter_content(chunk_size=8192): 
                                f.write(chunk)
                    console.print(f"[green]Downloaded: {img.get('FileName')}[/green]")
                else:
                    console.print(f"[red]Could not find download URL for {img.get('FileName')}[/red]")
            else:
                console.print(f"[red]Failed to get sizes for {img.get('FileName')}[/red]")

    console.print("\n[bold green]Download complete![/bold green]")

def list_photos(session, album):
    """ Helper to list photos in a specific album """
    album_uri = album.get("Uri")
    album_name = album.get("Name")
    
    # Fetch images in the album
    images_response = session.get(f"https://api.smugmug.com{album_uri}!images", headers={"Accept": "application/json"})
    
    if images_response.status_code == 200:
        images_data = images_response.json().get("Response", {}).get("AlbumImage", [])
        if not images_data:
            console.print(f"\n[yellow]No photos found in album: {album_name}[/yellow]")
            return

        from rich.table import Table
        table = Table(title=f"Photos in: {album_name}")
        table.add_column("#", style="bold white")
        table.add_column("FileName", style="cyan")
        table.add_column("Caption", style="magenta")

        for idx, img in enumerate(images_data, 1):
            table.add_row(str(idx), img.get("FileName"), img.get("Caption") or "")
        
        console.print(table)
    else:
        console.print(f"[red]Failed to fetch photos: {images_response.status_code}[/red]")

if __name__ == "__main__":
    app()
