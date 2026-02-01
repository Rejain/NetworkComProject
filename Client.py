import socket
import sys
import threading
import time

# Server Configuration
SERVER_IP = '127.0.0.1'  # The server's IP address
SERVER_PORT = 1205       # The port number for communication

# Global flag to track the connection status
is_connected = True


def close_connection(client_socket):
    """
    Disconnects the client from the server by closing the socket and updating the connection status.
    
    Args:
        client_socket (socket.socket): The client socket object to close.
    """
    global is_connected
    try:
        client_socket.close()
    except Exception as e:
        print(f"Error closing socket: {e}")
    finally:
        is_connected = False


def send_heartbeat(client_socket):
    """
    Periodically sends a heartbeat message to the server to check and maintain the connection.
    Run this in a separate thread.
    
    Args:
        client_socket (socket.socket): The client socket used for communication.
    """
    global is_connected
    while is_connected:
        time.sleep(3)  # Heartbeat interval (3 seconds)
        send_message("\r\n\n\r", client_socket)


def receive_messages(client_socket):
    """
    Listens for incoming messages from the server in a separate thread.
    Prints received messages to the console.
    Closes the connection if the server disconnects or an error occurs.
    
    Args:
        client_socket (socket.socket): The client socket to listen on.
    """
    global is_connected
    while is_connected:
        try:
            # Receive data up to 1024 bytes
            message = client_socket.recv(1024).decode('utf-8')
            if message:
                print(message)
            else:
                # An empty string implies the server has closed the connection
                print("Failed reaching server, closing connection.")
                close_connection(client_socket)
                break
        except Exception:
            if is_connected:
                print('Connection closed.')
                close_connection(client_socket)
            break


def send_message(message, client_socket):
    """
    Sends a message to the server encoded as UTF-8.
    If an error occurs during transmission, the client disconnects.
    
    Args:
        message (str): The text message to send.
        client_socket (socket.socket): The destination server socket.
    """
    global is_connected
    if is_connected:
        try:
            client_socket.send(message.encode('utf-8'))
        except Exception as error:
            print(f'Failed reaching server: {error}')
            close_connection(client_socket)


def start_client(server_ip, server_port):
    """
    Initializes and starts the client application.
    
    Workflow:
    1. Creates a TCP socket.
    2. Connects to the specified server.
    3. Handles user authentication (handle selection).
    4. Starts background threads for receiving messages and sending heartbeats.
    5. Enters a main loop to read user input and send messages.
    
    Args:
        server_ip (str): The IP address of the server.
        server_port (int): The port number of the server.
    """
    # 1. Create Socket
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        print('Creating socket...')
    except OSError as msg:
        print(f'Error in creating socket: {msg}')
        return

    # 2. Connect to Server
    try:
        print(f'Connecting to the server at {server_ip}:{server_port}...')
        client_socket.connect((server_ip, server_port))
        print('Connected successfully.')
        print('At any point write /quit to quit')
    except OSError as msg:
        client_socket.close()
        print(f'Error in connecting to server: {msg}')
        return

    # 3. Handle User Login / Handle Selection
    print('Hello and welcome to the best chat in the world!\nPlease Enter your preferred name: ')
    
    # Loop until a valid (unique) handle is accepted by the server
    return_code = "Bad_Handle"
    while return_code == "Bad_Handle":
        user_input = input('')
        try:
            send_message(user_input, client_socket)
            # Wait for server response regarding the handle
            return_code = client_socket.recv(1024).decode('utf-8')
            
            if return_code == "Bad_Handle":
                print('Handle taken, please choose another:')
        except Exception:
            close_connection(client_socket)
            return # Exit if connection fails during login

    # 4. Start Background Threads
    # Thread for receiving messages from server
    receive_thread = threading.Thread(target=receive_messages, args=(client_socket,))
    receive_thread.start()
    
    # Thread for sending heartbeats to keep connection alive
    heartbeat_thread = threading.Thread(target=send_heartbeat, args=(client_socket,))
    heartbeat_thread.start()

    # 5. Main Loop (Sending Messages)
    while is_connected:
        try:
            user_input = input('')
            send_message(user_input, client_socket)
            
            if user_input == "/quit":
                print('Quitting the server...')
                close_connection(client_socket)
                break
        except EOFError:
            # Handle case where input stream is closed (e.g. Ctrl+D)
            print('\nInput stream closed. Exiting...')
            close_connection(client_socket)
            break
        except Exception as e:
            if is_connected:
                print(f"Error in main loop: {e}")
                close_connection(client_socket)
            break


if __name__ == "__main__":
    start_client(SERVER_IP, SERVER_PORT)

    