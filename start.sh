#!/bin/bash

# Seamless Video Transition - Quick Start Script

echo "🎬 Seamless Video Transition System"
echo "===================================="
echo ""

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: Python 3 is required but not found"
    exit 1
fi

# Check if FFmpeg is available
if ! command -v ffmpeg &> /dev/null; then
    echo "❌ Error: FFmpeg is required but not found"
    echo "   Install with: brew install ffmpeg"
    exit 1
fi

# Function to generate transition
generate_transition() {
    echo "🔄 Generating transition configuration..."
    python3 generate_transition.py
    
    if [ $? -eq 0 ]; then
        echo "✅ Transition configuration generated successfully!"
    else
        echo "❌ Failed to generate transition configuration"
        exit 1
    fi
}

# Function to start server
start_server() {
    echo ""
    echo "🚀 Starting web server on port 8000..."
    echo "   Player URL: http://localhost:8000/player.html"
    echo ""
    echo "Press Ctrl+C to stop the server"
    echo ""
    
    # Open browser after a short delay
    sleep 2 && open http://localhost:8000/player.html &
    
    # Start server
    python3 -m http.server 8000
}

# Main menu
if [ "$1" == "--generate" ] || [ "$1" == "-g" ]; then
    generate_transition
elif [ "$1" == "--serve" ] || [ "$1" == "-s" ]; then
    start_server
elif [ "$1" == "--all" ] || [ "$1" == "-a" ]; then
    generate_transition
    start_server
elif [ "$1" == "--help" ] || [ "$1" == "-h" ]; then
    echo "Usage: ./start.sh [option]"
    echo ""
    echo "Options:"
    echo "  -a, --all        Generate transition and start server (recommended)"
    echo "  -g, --generate   Generate transition configuration only"
    echo "  -s, --serve      Start web server only"
    echo "  -h, --help       Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./start.sh --all       # Generate and start (first time)"
    echo "  ./start.sh --serve     # Just start server (if already generated)"
    echo ""
else
    echo "Choose an option:"
    echo "  1) Generate transition and start server (recommended)"
    echo "  2) Generate transition only"
    echo "  3) Start server only"
    echo "  4) Exit"
    echo ""
    read -p "Enter choice [1-4]: " choice
    
    case $choice in
        1)
            generate_transition
            start_server
            ;;
        2)
            generate_transition
            ;;
        3)
            start_server
            ;;
        4)
            echo "Goodbye!"
            exit 0
            ;;
        *)
            echo "Invalid choice"
            exit 1
            ;;
    esac
fi

