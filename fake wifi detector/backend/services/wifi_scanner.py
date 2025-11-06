import platform
import subprocess
import re
from typing import Dict, Any, List
import sys
import traceback


def _windows_wifi_info() -> Dict[str, Any]:
    # Initialize default return structure
    info: Dict[str, Any] = {
        "is_connected": False,
        "ssid": None,
        "bssid": None,
        "signal": None,
        "authentication": None,
        "channel": None,
        "available_networks": []
    }
    
    try:
        # Get current connection info
        interface_output = subprocess.check_output(
            ["netsh", "wlan", "show", "interfaces"],
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
        print("Interface info:", interface_output)  # Debug logging
        
        # Parse current connection info
        if "State : Connected" in interface_output:
            info["is_connected"] = True
            
            # Extract connected network details
            matches = {
                "ssid": re.search(r"^\s*SSID\s*:\s*(.*)$", interface_output, re.MULTILINE),
                "bssid": re.search(r"^\s*BSSID\s*:\s*(.*)$", interface_output, re.MULTILINE),
                "signal": re.search(r"^\s*Signal\s*:\s*(\d+)%$", interface_output, re.MULTILINE),
                "authentication": re.search(r"^\s*Authentication\s*:\s*(.*)$", interface_output, re.MULTILINE),
                "channel": re.search(r"^\s*Channel\s*:\s*(\d+)$", interface_output, re.MULTILINE)
            }
            
            # Update info with found values
            for key, match in matches.items():
                if match:
                    value = match.group(1).strip()
                    if key == "signal" or key == "channel":
                        try:
                            info[key] = int(value.replace("%", ""))
                        except ValueError:
                            info[key] = None
                    else:
                        info[key] = value
        
        # Get all available networks
        networks_output = subprocess.check_output(
            ["netsh", "wlan", "show", "networks", "mode=Bssid"],
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
        print("Networks found:", networks_output)  # Debug logging
        
        # Parse available networks
        networks: List[Dict[str, Any]] = []
        current_network = {}
        
        for line in networks_output.splitlines():
            line = line.strip()
            if "SSID" in line and ":" in line and "BSSID" not in line:
                if current_network:
                    networks.append(current_network.copy())
                current_network = {}
                current_network["ssid"] = line.split(":", 1)[1].strip()
            elif "Network type" in line:
                current_network["network_type"] = line.split(":", 1)[1].strip()
            elif "Authentication" in line:
                current_network["authentication"] = line.split(":", 1)[1].strip()
            elif "Encryption" in line:
                current_network["encryption"] = line.split(":", 1)[1].strip()
            elif "BSSID" in line:
                current_network["bssid"] = line.split(":", 1)[1].strip()
            elif "Signal" in line:
                try:
                    current_network["signal"] = int(line.split(":", 1)[1].strip().replace("%", ""))
                except ValueError:
                    current_network["signal"] = 0
        
        if current_network:
            networks.append(current_network.copy())
        
        info["available_networks"] = networks
        
    except subprocess.CalledProcessError as e:
        print(f"Error running netsh command: {str(e)}")
        print(f"Command output: {e.output if hasattr(e, 'output') else 'No output'}")
    except Exception as e:
        print(f"Unexpected error scanning WiFi: {str(e)}")
        traceback.print_exc()
    
    return info


def _placeholder_wifi_info() -> Dict[str, Any]:
    """Stub for non-Windows platforms."""
    return {
        "is_connected": False,
        "ssid": None,
        "bssid": None,
        "signal": None,
        "authentication": None,
        "channel": None,
        "available_networks": []
    }


def get_current_wifi_info() -> Dict[str, Any]:
    """Get WiFi information for the current platform."""
    try:
        system = platform.system().lower()
        print(f"Detecting WiFi on {system} platform")
        
        if system == "windows":
            return _windows_wifi_info()
            
        print(f"Platform {system} not yet supported")
        return _placeholder_wifi_info()
        
    except Exception as e:
        print(f"Critical error in get_current_wifi_info: {str(e)}")
        traceback.print_exc()
        return _placeholder_wifi_info()


