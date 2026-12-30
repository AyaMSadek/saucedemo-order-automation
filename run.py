"""
run.py
======
The manual entry point for the flow.

    python run.py

When it finishes, the PDF is in the folder set in .env (output/order_pdfs by default).
"""

from flow import order_processing_flow

if __name__ == "__main__":
    pdf_path = order_processing_flow()
    print()
    print("Order placed successfully.")
    print("Order file:", pdf_path)
