from fpdf import FPDF

# Paragraph 1: Direct Plagiarism (Will highlight red via FAISS)
PLAGIARIZED_INTRO = (
    "This paper introduces a novel architecture for semantic plagiarism detection. "
    "Traditional lexical analyze tools fail to capture the underlying meaning of text, "
    "making them vulnerable to simple synonym substitution and structural reordering."
)

# Paragraph 2: Completely Original Text (Will remain unhighlighted)
ORIGINAL_MIDDLE = (
    "In completely unrelated news, the Mars rover recently discovered traces of ancient "
    "water beneath the Martian crust. This geological anomaly suggests that the red planet "
    "may have harbored microbial life billions of years ago. Scientists are currently "
    "analyzing the soil samples to confirm the presence of organic compounds."
)

# Paragraph 3: Adversarial Paraphrasing (Will highlight red via LLM Arbiter)
PARAPHRASED_CONCLUSION = (
    "By leveraging advanced neural networks, the proposed system transcends basic string matching. "
    "Furthermore, we demonstrate that structural reordering and synonym replacement "
    "do not degrade the accuracy of this new pipeline."
)

class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'Mixed Results Integration Test', 0, 1, 'C')
        self.ln(5)

    def chapter_body(self, body):
        self.set_font('Arial', '', 12)
        self.multi_cell(0, 8, body)
        self.ln(8) # Add spacing between paragraphs

def generate_mixed_pdf():
    pdf = PDF()
    pdf.add_page()
    
    # Inject the three paragraphs sequentially
    pdf.chapter_body(PLAGIARIZED_INTRO)
    pdf.chapter_body(ORIGINAL_MIDDLE)
    pdf.chapter_body(PARAPHRASED_CONCLUSION)
    
    output_filename = "mixed_results_test.pdf"
    pdf.output(output_filename)
    print(f"Successfully generated {output_filename}")

if __name__ == "__main__":
    generate_mixed_pdf()