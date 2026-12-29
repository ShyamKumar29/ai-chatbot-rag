BACKEND:

Step 1 - Create a virtual environment
Go to the backend folder and run:

python -m venv .venv
.venv\Scripts\activate

....................................................

Step 2 - Install required Python packages

pip install -r requirements.txt

....................................................

Step 3 - Install spaCy English model

python -m spacy download en_core_web_sm

....................................................

Step 4 - Create the .env file
Inside backend/.env add:

JWT_SECRET=your_secret
GOOGLE_API_KEY=your_google_key
GOOGLE_CSE_ID=your_cse_id

....................................................

Step 5 - Download the SentenceTransformer embedding model

python models.py --embed-id sentence-transformers/all-MiniLM-L6-v2

This creates:
models/sentence-transformer/

....................................................

Step 6 - Download the Phi-2 4-bit model

python models.py --hf-id microsoft/phi-2 --out-dir models/phi-2-4bit

This creates:
models/phi-2-4bit/

(Phi-2 is disabled in main.py for low-end PCs)

....................................................

Step 7 - Initialize tenants and users

python test.py

This creates tenants:
tenant001, tenant002, tenant003
And users:
sharv@techco.com

aishu@dataflow.com

vik@pixeldyn.com

....................................................

Step 8 - Add documents
Place PDFs inside:

data/tenants/<tenant_id>/documents/

Example:
data/tenants/tenant001/documents/policy.pdf

....................................................

Step 9 - Build FAISS indexes

POST http://localhost:8000/update_index/

This extracts text, chunks it, embeds it, and updates FAISS.

....................................................

Step 10 - Start the FastAPI backend

uvicorn main:app --reload --host 0.0.0.0 --port 8000

....................................................

Step 11 - Login

POST http://localhost:8000/login/

Form-data:
email = sharv@techco.com

password = secure123

Response returns access_token and tenant_id.

....................................................

Step 12 - Use the access token
Send this header in all requests:

Authorization: Bearer <token>

....................................................

Step 13 - Ask a question

POST http://localhost:8000/ask_question/

Form-data:
query = your_question_here

Response includes FAISS results and Google search results.

....................................................

Step 14 - Optional: Enable Phi-2 model

In main.py:

Uncomment:
phi_client = Phi2Client()

Replace:
"answer": "-"

With:

combined_context = " ".join(results)
answer = phi_client.generate_answer(query, combined_context)

....................................................
....................................................

FRONTEND:

Step 1 - Go to the frontend folder
Navigate to:

chat-frontend/

....................................................

Step 2 - Install dependencies
If node_modules does NOT exist on the new machine, run:

npm install

This will regenerate node_modules based on package.json.

....................................................

Step 3 - Configure backend API URL
Open the file:

src/services/api.js
(or api.ts depending on your project)

Set backend URL:

const BASE_URL = "http://localhost:8000
";

If backend is hosted anywhere else, update the URL accordingly.

....................................................

Step 4 - Start the development server

npm run dev

Your app will open at something like:

http://localhost:5173

....................................................

Step 5 - Login using seeded users
Use any user you created via test.py. Example:

email: sharv@techco.com

password: secure123

The frontend should save the JWT token and tenant_id after login.

....................................................

Step 6 - Ask questions in the chat window
Type your query.
Frontend sends:

POST /ask_question/
Authorization: Bearer <your_token>

The response contains:

FAISS search results

Google Custom Search results

Placeholder answer until Phi-2 is enabled

....................................................

Step 7 - Display of sources
The frontend will show:

document snippets retrieved from FAISS

external web links from Google CSE

....................................................

Step 8 - Logout
Frontend clears the saved token and returns to login screen.

....................................................