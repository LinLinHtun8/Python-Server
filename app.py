from flask import Flask, request, jsonify
import json
import requests
from helper import load_all_documents
from flask import Flask, request, jsonify
import json
import requests
import socket
import threading
import time # For a small delay if needed, though not strictly required for this logic

# Assuming helper.py and load_all_documents exist in the same directory
# from helper import load_all_documents

app = Flask(__name__)

OLLAMA_URL = "http://localhost:11434/api/generate"
# Define a specific UDP port for server discovery
DISCOVERY_PORT = 12345
DISCOVERY_MESSAGE_REQUEST = "CHATBOT_SERVER_DISCOVERY_REQUEST"
DISCOVERY_MESSAGE_RESPONSE_PREFIX = "CHATBOT_SERVER_IP:"

def udp_discovery_listener():
    """
    Listens for UDP broadcast discovery requests and responds with the server's IP.
    This function runs in a separate thread.
    """
    # Create a UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Allow address reuse to prevent 'Address already in use' errors
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # Bind to all available network interfaces on the discovery port
    sock.bind(('0.0.0.0', DISCOVERY_PORT))
    print(f"UDP discovery listener started on port {DISCOVERY_PORT}")

    while True:
        try:
            # Receive data and address of the sender
            data, addr = sock.recvfrom(1024) # Buffer size 1024 bytes
            received_message = data.decode('utf-8')

            # Check if the received message is our discovery request
            if received_message == DISCOVERY_MESSAGE_REQUEST:
                print(f"Received discovery request from {addr[0]}:{addr[1]}")

                # Get the server's actual IP address on the network
                # This approach attempts to find the host's IP that is likely
                # reachable by external devices. It's a common heuristic.
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    # Connect to an external host (doesn't send data, just gets local IP)
                    s.connect(("8.8.8.8", 80))
                    server_ip = s.getsockname()[0]
                except Exception:
                    server_ip = "127.0.0.1" # Fallback to loopback if no external connection
                finally:
                    s.close()

                response_message = f"{DISCOVERY_MESSAGE_RESPONSE_PREFIX}{server_ip}"
                print(f"Replying with server IP: {server_ip}")

                # Send the IP address back to the client that sent the request
                sock.sendto(response_message.encode('utf-8'), addr)
            # else:
            #    print(f"Received unknown UDP message: {received_message} from {addr[0]}")

        except Exception as e:
            print(f"UDP listener error: {e}")
        # A small sleep to prevent the loop from consuming too much CPU, though for I/O bound
        # operations like socket.recvfrom, it's often not strictly necessary.
        time.sleep(0.01)

# Start the UDP listener in a separate thread when the Flask application starts
# Make it a daemon thread so it exits automatically when the main Flask app exits
udp_thread = threading.Thread(target=udp_discovery_listener, daemon=True)
udp_thread.start()


@app.route("/ask", methods=["POST"])
def ask_model():
    user_question = request.get_json(force=True)
    q = user_question.get('prompt', '') # Use .get() with a default to avoid KeyError if 'prompt' is missing
    print("Question:", q)

    if not q: # Check if q is empty
        return jsonify({"error": "No question provided"}), 400

    
    context = load_all_documents()
    prompt = f"Answer the Question normally, only IF user ask about the scam and cyber security use the following document to help answer:\n\n{context}\n\nQuestion: {q}"

    payload = {
        "model": "gemma:2b", 
        "prompt": prompt
    }

    try:
        # Use a timeout for the request to Ollama
        r = requests.post(OLLAMA_URL, json=payload, stream=True, timeout=120) # 120 seconds timeout
        r.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)

        final_response = ""
        for line in r.iter_lines():
            if line:
                try:
                    text = line.decode("utf-8")
                    json_line = json.loads(text)
                    final_response += json_line.get("response", "")
                except json.JSONDecodeError:
                    print(f"Warning: Could not decode JSON from line: {text}")
                    # Handle lines that are not valid JSON if necessary
                except Exception as line_e:
                    print(f"Error processing Ollama line: {line_e} for line: {text}")


        print("Final response:", final_response)
        return jsonify({"response": final_response})

    except requests.exceptions.RequestException as req_e:
        # Catch requests-specific exceptions for better error messages
        return jsonify({"error": f"Network or Ollama server error: {req_e}"}), 500
    except Exception as e:
        # Catch any other unexpected errors
        return jsonify({"error": f"An unexpected error occurred: {e}"}), 500

if __name__ == "__main__":
    # Ensure Flask listens on all interfaces (0.0.0.0) so it's reachable from other devices
    app.run(host="0.0.0.0", port=5000)
