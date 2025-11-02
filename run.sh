#!/bin/bash

# Performance Analytics Platform - Run Script
# Provides easy access to all components

show_menu() {
    clear
    echo "╔════════════════════════════════════════════════════════╗"
    echo "║   Company Performance Analytics Platform              ║"
    echo "╚════════════════════════════════════════════════════════╝"
    echo ""
    echo "What would you like to do?"
    echo ""
    echo "  1) Upload Data (Ingestion App)"
    echo "  2) Generate Reports (AI Analysis)"
    echo "  3) View Dashboard (Interactive)"
    echo "  4) Full Workflow (Upload → Generate → Dashboard)"
    echo "  5) Check Status"
    echo "  6) Setup/Install Dependencies"
    echo "  0) Exit"
    echo ""
    echo -n "Enter your choice [0-6]: "
}

check_venv() {
    if [ ! -d "venv" ]; then
        echo "Virtual environment not found!"
        echo "Run option 6 to setup first."
        exit 1
    fi
}

activate_venv() {
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
        source venv/Scripts/activate
    else
        source venv/bin/activate
    fi
}

check_env() {
    if [ ! -f ".env" ]; then
        echo ".env file not found!"
        echo "Please create .env from .env.example and add your API keys."
        exit 1
    fi
}

run_ingest() {
    echo ""
    echo "Starting Ingestion Web App..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    check_venv
    check_env
    activate_venv
    python ingest_app.py
}

run_generate() {
    echo ""
    echo "Generating Performance Reports..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    check_venv
    check_env
    activate_venv
    python generate_reports.py
    echo ""
    echo "Reports generated successfully!"
    echo "Press Enter to continue..."
    read
}

run_dashboard() {
    echo ""
    echo "Starting Performance Dashboard..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    if [ ! -f "data/performance_data.json" ]; then
        echo " No reports found!"
        echo "Please run 'Generate Reports' first (option 2)."
        echo ""
        echo "Press Enter to continue..."
        read
        return
    fi
    
    check_venv
    check_env
    activate_venv
    python dashboard_app.py
}

run_full_workflow() {
    echo ""
    echo " Running Full Workflow..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    echo "Step 1: Upload Data"
    echo "Opening ingestion app in 3 seconds..."
    echo "(Upload your files, then close the browser window)"
    sleep 3
    
    check_venv
    check_env
    activate_venv
    
    # Run ingestion app briefly
    timeout 300 python ingest_app.py || true
    
    echo ""
    echo "Step 2: Generate Reports"
    python generate_reports.py
    
    echo ""
    echo "Step 3: Launch Dashboard"
    python dashboard_app.py
}

check_status() {
    clear
    echo "📋 System Status"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    
    # Check virtual environment
    if [ -d "venv" ]; then
        echo " Virtual environment: Found"
    else
        echo " Virtual environment: Not found"
    fi
    
    # Check .env file
    if [ -f ".env" ]; then
        echo " Configuration file: Found"
        
        # Check for API keys (without revealing them)
        if grep -q "SUPERMEMORY_API_KEY=sm_" .env; then
            echo " Supermemory API key: Configured"
        else
            echo "  Supermemory API key: Not configured"
        fi
        
        if grep -q "OPENAI_API_KEY=sk-" .env; then
            echo " OpenAI API key: Configured"
        else
            echo "  OpenAI API key: Not configured"
        fi
    else
        echo " Configuration file: Not found"
    fi
    
    # Check data directory
    if [ -d "data" ]; then
        echo " Data directory: Found"
        
        if [ -f "data/performance_data.json" ]; then
            num_employees=$(grep -o "employee" data/performance_data.json | wc -l)
            echo "    Reports available for $num_employees employees"
        else
            echo "     No reports generated yet"
        fi
    else
        echo " Data directory: Not found"
    fi
    
    # Check uploads directory
    if [ -d "uploads" ]; then
        echo " Uploads directory: Found"
    else
        echo " Uploads directory: Not found"
    fi
    
    # Check templates
    if [ -f "templates/upload.html" ]; then
        echo " Upload template: Found"
    else
        echo " Upload template: Not found"
    fi
    
    echo ""
    echo "Press Enter to continue..."
    read
}

run_setup() {
    echo ""
    echo "  Running Setup..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    if [ -f "setup.sh" ]; then
        chmod +x setup.sh
        ./setup.sh
    else
        echo "  setup.sh not found!"
        echo "Running manual setup..."
        
        # Create directories
        mkdir -p templates uploads data
        
        # Create .env if not exists
        if [ ! -f ".env" ] && [ -f ".env.example" ]; then
            cp .env.example .env
            echo " Created .env file from template"
        fi
        
        # Create virtual environment
        if [ ! -d "venv" ]; then
            python -m venv venv
            echo " Created virtual environment"
        fi
        
        # Install dependencies
        activate_venv
        pip install --upgrade pip
        pip install -r requirements.txt
        echo " Installed dependencies"
    fi
    
    echo ""
    echo "Press Enter to continue..."
    read
}

# Main loop
while true; do
    show_menu
    read choice
    
    case $choice in
        1)
            run_ingest
            ;;
        2)
            run_generate
            ;;
        3)
            run_dashboard
            ;;
        4)
            run_full_workflow
            ;;
        5)
            check_status
            ;;
        6)
            run_setup
            ;;
        0)
            echo ""
            echo " Goodbye!"
            exit 0
            ;;
        *)
            echo ""
            echo " Invalid choice. Please try again."
            sleep 2
            ;;
    esac
done