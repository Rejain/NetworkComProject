import socket
import sys
import threading

# Server Configuration
SERVER_HOST = '127.0.0.1'  # Localhost IP address
SERVER_PORT = 1205         # Port number to listen on

# Data structures to store client information
# Maps client sockets to their handles (usernames)
connected_clients = {}  

def disconnect_client(client_socket):
    """
    Handles client disconnection by removing the client from the client list
    and notifying other connected clients.
    
    Args:
        client_socket (socket.socket): The socket of the client to disconnect.
    """
    try:
        client_socket.close()
    except Exception as e:
        print(f"Error closing socket: {e}")

    handle = connected_clients.get(client_socket, None)
    if handle:
        del connected_clients[client_socket]
        print_connection_log(handle, False)
        # Notify all other clients
        for member_socket in connected_clients:
            send_server_message(f'{handle} has left the chat!', member_socket)


def send_server_message(message, client_socket):
    """
    Sends a message from the server (system message) to a specific client.
    
    Args:
        message (str): The message content.
        client_socket (socket.socket): The recipient client socket.
    """
    formatted_message = '\033[32mServer:\033[0m ' + message
    try: 
        client_socket.send(formatted_message.encode('utf-8'))
    except Exception:
        disconnect_client(client_socket)


def handle_private_message(message, client_socket, client_address):
    """
    Parses and handles private messages between clients.
    Expected format: /message <target_handle> <message>
    
    Args:
        message (str): The full message string received from the client.
        client_socket (socket.socket): The sender's socket.
        client_address (tuple): The sender's IP address and port.
    """
    # Remove the command prefix
    content_only = message[len("/message "):]
    parts = content_only.split(" ", 1)
    
    if len(parts) < 2:
        send_server_message("Invalid use of /message. Usage: /message <target> <text>", client_socket)
        return
    
    target_handle = parts[0]
    message_content = parts[1]
    
    # Check if user is messaging themselves
    sender_handle = connected_clients[client_socket]
    if target_handle.lower() == sender_handle.lower():
        final_message = 'Internal monologue: ' + message_content
    else:
        final_message = f'{sender_handle} messaged you: ' + message_content
        
    deliver_private_message(final_message, target_handle, client_socket, client_address)


def deliver_private_message(message, target_handle, sender_socket, sender_address):
    """
    Delivers a formatted private message to a specific target client.
    
    Args:
        message (str): The formatted message to be sent.
        target_handle (str): The handle of the recipient.
        sender_socket (socket.socket): The socket of the sender.
        sender_address (tuple): The address of the sender.
    """
    sender_handle = connected_clients[sender_socket]
    
    for client_sock, handle in connected_clients.items():
        if handle.lower() == target_handle.lower():
            try:
                client_sock.send(message.encode('utf-8'))
                send_server_message('Successfully sent message', sender_socket)
                
                # Feedback to the sender
                if target_handle.lower() == sender_handle.lower():
                    print(f'{sender_handle} {sender_address} messaged himself')
                else:
                    print(f'{sender_handle} {sender_address} sent a message to {target_handle}')
                return
            except Exception:
                print(f'A private message from {sender_handle} {sender_address} did not reach {target_handle}')
                disconnect_client(client_sock)
                
    # If target not found
    print(f'{sender_handle} attempted to message {target_handle}, but they do not exist!')
    send_server_message(f'Could not send message to {target_handle}', sender_socket)


def send_connected_users(client_socket):
    """
    Sends a list of all connected users to the requesting client.
    
    Args:
        client_socket (socket.socket): The client requesting the list.
    """
    other_users = [handle for sock, handle in connected_clients.items() if sock != client_socket]
    
    if other_users:
        users_str = ", ".join(other_users)
        send_server_message(f'Current users online: {users_str}', client_socket)
    else:
        send_server_message('No other users connected. You are all alone!', client_socket)


def process_client_message(message, client_socket, client_address):
    """
    Differentiates between different types of inputs (commands vs chat) 
    and routes them to the appropriate handler.
    
    Args:
        message (str): The received message.
        client_socket (socket.socket): The client who sent the message.
        client_address (tuple): The address of the client.
    """
    if message.startswith("/message"):
        handle_private_message(message, client_socket, client_address)
    elif message == "/quit":
        disconnect_client(client_socket)
    elif message == "/users":
        send_connected_users(client_socket)
    elif message == "\r\n\n\r":
        return
    elif message.startswith("/"):
        send_server_message('Pleases use a valid command (/mesage, /quit or /users)', client_socket)
    else:
        send_server_message('Pleases specify a command before sending a message', client_socket)


def handle_client_session(client_socket, client_address):
    """
    Manages the persistent communication session with an individual client.
    Runs in a separate thread.
    
    Args:
        client_socket (socket.socket): The connected client socket.
        client_address (tuple): The client's address.
    """
    send_server_message('In order to message someone use /message <handle> <text>, to see what users are available to message to, use /users', client_socket)
    
    current_handle = connected_clients[client_socket]
    print_connection_log(current_handle, True)
    
    # Notify others of the new arrival
    for existing_client in connected_clients:
        if existing_client != client_socket:
            send_server_message(f'{current_handle} has entered the chat!', existing_client)

    # Send list of connected users to the new client
    other_users = [handle for sock, handle in connected_clients.items() if sock != client_socket]
    
    if other_users:
        users_str = ", ".join(other_users)
        send_server_message(f'Current users online: {users_str}', client_socket)
    else:
        send_server_message('No other users connected. Please wait for someone to join!', client_socket)
            
    # Main listening loop for this client
    while True:
        try:
            message = client_socket.recv(1024).decode('utf-8')
            if not message:
                disconnect_client(client_socket)
                break
            process_client_message(message, client_socket, client_address)
        except Exception:
            disconnect_client(client_socket)
            break

def print_connection_log(handle, connected):
    conn_string = 'connected' if connected else 'disconnected'
    print(f'\033[31mCONNECTION LOG\033[0m {handle} {conn_string}')

def accept_new_connections(server_socket):
    """
    Accepts new incoming client connections, negotiates a unique handle,
    and starts a new thread for the client session.
    
    Args:
        server_socket (socket.socket): The main listening server socket.
    """
    try:
        client_sock, client_addr = server_socket.accept()
    except OSError:
        return

    handle = None
    try:
        # Loop until a unique handle is negotiated
        while handle is None: 
            handle = client_sock.recv(1024).decode('utf-8')
            for existing_sock in connected_clients:
                if handle.lower() == connected_clients[existing_sock].lower():
                    try:
                        client_sock.send("Bad_Handle".encode('utf-8'))
                        handle = None
                    except Exception:
                        disconnect_client(client_sock)
                        return
                    break # Break inner loop to retry recv
        
        # Confirm handle acceptance
        try:
            client_sock.send("Ack_Handle".encode('utf-8'))
        except Exception:
            disconnect_client(client_sock)
            return

        # Register the client
        connected_clients[client_sock] = handle
        
    except Exception:
        disconnect_client(client_sock)
        return

    # Set timeout to prevent suspended clients from hoarding resources
    client_sock.settimeout(12) 
    
    # Start client handler thread
    threading.Thread(target=handle_client_session, args=(client_sock, client_addr)).start()


def start_server(host, port):
    """
    Initializes and starts the server.
    Binds the socket and enters the main loop to accept connections.
    
    Args:
        host (str): The IP address to bind to.
        port (int): The port number to bind to.
    """
    try: 
        server_socket = socket.socket()
        print('Creating socket...')
    except OSError as msg:
        print(f'Error in creating socket: {msg}')
        return

    try:
        server_socket.bind((host, port))
        server_socket.listen(5)
        print(f'Binding socket, starting server on port {port}')
    except OSError as msg:
        server_socket.close()
        print(f'Error in binding socket: {msg}')
        return
        
    if server_socket is None:
        sys.exit(1)
        
    while True:
        accept_new_connections(server_socket)


if __name__ == "__main__":
    start_server(SERVER_HOST, SERVER_PORT)
