from mistralai.client import MistralClient
from mistralai.models.chat_completion import ChatMessage
from config import Config
from typing import List, Dict, Optional

class MistralService:
    """Service for interacting with Mistral AI API"""
    
    def __init__(self):
        # Strip whitespace from API key to avoid authentication errors
        api_key = Config.MISTRAL_API_KEY.strip() if Config.MISTRAL_API_KEY else ""
        self.client = MistralClient(api_key=api_key)
        self.model = Config.MISTRAL_MODEL
    
    def generate_response(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """
        Generate a response from Mistral AI
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0 to 1.0)
        
        Returns:
            Generated response text
        """
        try:
            chat_messages = [
                ChatMessage(role=msg['role'], content=msg['content'])
                for msg in messages
            ]
            
            response = self.client.chat(
                model=self.model,
                messages=chat_messages,
                temperature=temperature
            )
            
            return response.choices[0].message.content
        
        except Exception as e:
            print(f"Error calling Mistral API: {e}")
            return f"Error: {str(e)}"
    
    def extract_skills_from_resume(self, resume_text: str) -> Dict:
        """
        Extract skills from resume text using Mistral AI
        
        Args:
            resume_text: The text content of the resume
        
        Returns:
            Dictionary with extracted skills and analysis
        """
        prompt = f"""Analyze the following resume and extract details.
Resume Text:
{resume_text}

Provide the response in STRICT JSON format with the following keys and structure:
{{
    "technical_skills": ["skill1", "skill2"],
    "soft_skills": ["skill1", "skill2"],
    "domain_expertise": ["area1", "area2"],
    "experience_years": "X years",
    "skill_level": "Fresher/Junior/Mid/Senior"
}}
Ensure technical_skills and soft_skills are arrays of strings."""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.1)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error, using fallback extraction: {response}")
            return self._fallback_skill_extraction(resume_text)
        
        try:
            import json
            # Extract JSON from potential markdown blocks
            clean_response = response.replace('```json', '').replace('```', '').strip()
            start_idx = clean_response.find('{')
            end_idx = clean_response.rfind('}') + 1
            if start_idx != -1:
                json_str = clean_response[start_idx:end_idx]
                result = json.loads(json_str)
                # Validate that we have actual skills
                if not result.get('technical_skills') and not result.get('soft_skills'):
                    return self._fallback_skill_extraction(resume_text)
                return result
            return self._fallback_skill_extraction(resume_text)
        except:
            return self._fallback_skill_extraction(resume_text)
    
    def _fallback_skill_extraction(self, resume_text: str) -> Dict:
        """Fallback method to extract skills using regex when API fails"""
        import re
        
        # Common technical skills to look for
        tech_skills_patterns = [
            r'\b(Python|Java|JavaScript|C\+\+|C#|Ruby|PHP|Swift|Kotlin|Go|Rust)\b',
            r'\b(React|Angular|Vue|Node\.js|Django|Flask|Spring|Express)\b',
            r'\b(SQL|MySQL|PostgreSQL|MongoDB|Redis|Oracle|SQLite)\b',
            r'\b(AWS|Azure|GCP|Docker|Kubernetes|Jenkins|Git|CI/CD)\b',
            r'\b(HTML|CSS|TypeScript|REST|API|GraphQL|Microservices)\b',
            r'\b(Machine Learning|AI|Data Science|Deep Learning|NLP|Computer Vision)\b',
            r'\b(Pandas|NumPy|TensorFlow|PyTorch|Scikit-learn)\b'
        ]
        
        # Common soft skills
        soft_skills_patterns = [
            r'\b(Leadership|Communication|Teamwork|Problem[- ]solving)\b',
            r'\b(Critical thinking|Creativity|Adaptability|Time management)\b',
            r'\b(Collaboration|Presentation|Analytical|Interpersonal)\b'
        ]
        
        technical_skills = set()
        soft_skills = set()
        
        # Extract technical skills
        for pattern in tech_skills_patterns:
            matches = re.findall(pattern, resume_text, re.IGNORECASE)
            technical_skills.update(matches)
        
        # Extract soft skills
        for pattern in soft_skills_patterns:
            matches = re.findall(pattern, resume_text, re.IGNORECASE)
            soft_skills.update(matches)
        
        # Determine experience level
        experience_years = "Not specified"
        exp_match = re.search(r'(\d+)\+?\s*years?\s*(?:of\s*)?experience', resume_text, re.IGNORECASE)
        if exp_match:
            years = int(exp_match.group(1))
            experience_years = f"{years} years"
            if years < 2:
                skill_level = "Fresher"
            elif years < 4:
                skill_level = "Junior"
            elif years < 7:
                skill_level = "Mid"
            else:
                skill_level = "Senior"
        else:
            skill_level = "Junior"
        
        return {
            "technical_skills": list(technical_skills) if technical_skills else ["Programming", "Software Development"],
            "soft_skills": list(soft_skills) if soft_skills else ["Communication", "Teamwork"],
            "domain_expertise": ["Software Engineering"],
            "experience_years": experience_years,
            "skill_level": skill_level
        }
    
    def match_resume_to_job(self, resume_skills: Dict, job_description: str) -> Dict:
        """
        Match resume skills to job description
        """
        prompt = f"""Compare the candidate's skills with the job requirements.
Candidate Skills: {resume_skills}
Job Description: {job_description}

Provide response in STRICT JSON format:
{{
    "match_score": 75,
    "ats_score": 80,
    "missing_skills": ["skillA", "skillB"],
    "matching_skills": ["skillC", "skillD"],
    "recommendations": ["Do X", "Learn Y"]
}}
IMPORTANT: 
1. ats_score MUST be calculated based on the number of matching keywords divided by total required keywords in JD. Be strict. If they miss core skills, score should be low (<60). If they have most, score high (>80).
2. missing_skills must be a LIST of specific skill names (e.g. 'React', 'Docker') that are required but missing.
3. Do NOT list skills if the candidate has a functional equivalent (e.g., if JD asks for 'AWS' and candidate has 'Azure', do NOT list it as missing).
4. Do NOT list 'System Design' or 'Cloud Architecture' unless the role is Senior/Architect.
5. Do NOT just say 'technical_skills'.
6. Do NOT output static example numbers like 80 or 75. CALCULATE the real score."""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.1)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in job matching, using fallback: {response}")
            return self._fallback_job_matching(resume_skills, job_description)
        
        try:
            import json
            clean_response = response.replace('```json', '').replace('```', '').strip()
            start_idx = clean_response.find('{')
            end_idx = clean_response.rfind('}') + 1
            if start_idx != -1:
                json_str = clean_response[start_idx:end_idx]
                result = json.loads(json_str)
                # Validate result has required fields
                if 'ats_score' not in result or 'missing_skills' not in result:
                    return self._fallback_job_matching(resume_skills, job_description)
                return result
            return self._fallback_job_matching(resume_skills, job_description)
        except:
            return self._fallback_job_matching(resume_skills, job_description)
    
    def _fallback_job_matching(self, resume_skills: Dict, job_description: str) -> Dict:
        """Fallback method for job matching when API fails"""
        import re
        
        # Extract technical skills from resume
        tech_skills = resume_skills.get('technical_skills', [])
        
        # Simple keyword matching
        jd_lower = job_description.lower()
        matching_skills = []
        missing_skills = []
        
        # Check which skills match
        for skill in tech_skills:
            if skill.lower() in jd_lower:
                matching_skills.append(skill)
        
        # Common skills that might be missing (basic check)
        common_required = ['Python', 'Java', 'JavaScript', 'React', 'Node.js', 'SQL', 'AWS', 'Docker', 'Git']
        for skill in common_required:
            if skill.lower() in jd_lower and skill not in tech_skills:
                missing_skills.append(skill)
        
        # Calculate basic ATS score
        if len(tech_skills) > 0:
            match_score = min(100, int((len(matching_skills) / max(len(tech_skills), 1)) * 100))
            ats_score = max(50, min(85, match_score))  # Reasonable range
        else:
            match_score = 50
            ats_score = 50
        
        return {
            "match_score": match_score,
            "ats_score": ats_score,
            "missing_skills": missing_skills[:5] if missing_skills else ["No critical skills missing"],
            "matching_skills": matching_skills if matching_skills else tech_skills[:3],
            "recommendations": ["Review job description carefully", "Highlight relevant experience"]
        }


    def analyze_introduction(self, intro_text: str) -> Dict:
        """
        Analyze candidate's self-introduction
        """
        prompt = f"""Analyze the following self-introduction from a job candidate.
Introduction: "{intro_text}"

Extract the following in STRICT JSON format:
{{
    "spoken_skills": ["skill1", "skill2"],
    "experience_summary": "Brief summary...",
    "key_projects": ["project1", "project2"],
    "confidence_level": "High/Medium/Low"
}}
Ensure spoken_skills is a list of strings."""
        
        messages = [{"role": "user", "content": prompt}]
        response = self.generate_response(messages, temperature=0.2)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in intro analysis, using fallback")
            return {
                "spoken_skills": ["Communication", "Technical Skills"],
                "experience_summary": "Candidate provided introduction",
                "key_projects": [],
                "confidence_level": "Medium",
                "score": 70,
                "overall_score": 70
            }
        
        try:
            import json
            clean_response = response.replace('```json', '').replace('```', '').strip()
            start_idx = clean_response.find('{')
            end_idx = clean_response.rfind('}') + 1
            if start_idx != -1:
                result = json.loads(clean_response[start_idx:end_idx])
                # Add score for voice round
                if 'score' not in result:
                    result['score'] = 70
                if 'overall_score' not in result:
                    result['overall_score'] = 70
                return result
            return {"spoken_skills": [], "experience_summary": "", "key_projects": [], "confidence_level": "Medium", "score": 70, "overall_score": 70}
        except:
            return {"spoken_skills": [], "experience_summary": "", "key_projects": [], "confidence_level": "Medium", "score": 70, "overall_score": 70}
    
    def generate_hr_question(self, context: Dict, conversation_history: List[Dict] = None, tone: str = 'friendly') -> str:
        """
        Generate HR interview question based on context with tone variation
        
        Args:
            context: User profile and interview context
            conversation_history: Previous Q&A in the interview
            tone: Interview tone - 'friendly' or 'strict'
        
        Returns:
            Generated HR question
        """
        history_text = ""
        if conversation_history:
            history_text = "\n".join([
                f"Q: {item['question']}\nA: {item['answer']}"
                for item in conversation_history[-3:]  # Last 3 exchanges
            ])
        
        # Define tone-specific instructions
        tone_instructions = {
            'friendly': "You are a warm, encouraging HR interviewer. Be supportive and conversational. Make the candidate feel comfortable.",
            'strict': "You are a professional, formal HR interviewer. Be direct and thorough. Ask probing follow-up questions."
        }
        
        system_prompt = tone_instructions.get(tone, tone_instructions['friendly'])
        
        prompt = f"""Generate a relevant interview question based on:

Candidate Profile:
- Name: {context.get('name', 'Candidate')}
- Experience Level: {context.get('experience_level', 'Not specified')}
- Target Role: {context.get('target_role', 'Not specified')}

Previous Conversation:
{history_text if history_text else 'This is the start of the interview.'}

INSTRUCTION: 
1. You MUST reference specific details from the Candidate Profile, such as their specific projects, skills from resume, or points mentioned in their intro. 
2. Do NOT be generic. If they know 'React', ask about React. If they mentioned 'hiking' in intro, use it as an icebreaker if appropriate.
3. ADAPT to the conversation history. Do NOT ask questions that are similar to previous ones.
4. BE UNIQUE AND SPECIFIC to this candidate.

Generate ONE short, natural, conversational HR interview question (max 15 words) that strictly relates to their profile/intro.
Do not include any preamble, just the question."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]
        
        return self.generate_response(messages, temperature=0.8)
    
    def analyze_hr_response(self, question: str, answer: str, context: Dict) -> Dict:
        """
        Analyze candidate's HR interview response
        
        Args:
            question: The question asked
            answer: Candidate's answer
            context: Interview context
        
        Returns:
            Analysis with score and feedback
        """
        prompt = f"""Analyze this HR interview response:

Question: {question}
Answer: {answer}

Evaluate on:
1. Relevance (0-10)
2. Clarity (0-10)
3. Confidence (0-10)
4. Completeness (0-10)
5. score (0-100)
6. Strengths
7. Areas for improvement
8. Suggested better answer

Provide response in JSON format. For "score", ensure it is a NUMBER between 0-100.
If "score" is missing, calculate it as average of 0-10 ratings * 10."""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.3)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in HR analysis, using fallback scoring")
            # Simple fallback scoring based on answer length and keywords
            score = min(85, max(50, len(answer.split()) * 5))  # Basic scoring
            return {
                "score": score,
                "overall_score": score,
                "relevance": 7,
                "clarity": 7,
                "confidence": 7,
                "completeness": 7,
                "strengths": ["Provided a response"],
                "areas_for_improvement": ["Could provide more specific examples"],
                "suggested_better_answer": "Consider adding specific examples from your experience."
            }
        
        try:
            import json
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                result = json.loads(json_str)
                # Ensure score field exists
                if 'score' not in result and 'overall_score' not in result:
                    result['score'] = 70
                return result
            else:
                return {"score": 70, "overall_score": 70, "raw_analysis": response}
        except:
            return {"score": 70, "overall_score": 70, "raw_analysis": response}
    
    def generate_feedback(self, interview_data: Dict) -> Dict:
        """
        Generate comprehensive feedback for completed interview
        
        Args:
            interview_data: Complete interview session data
        
        Returns:
            Detailed feedback and recommendations
        """
        prompt = f"""Provide comprehensive interview feedback based on:

Interview Performance:
{interview_data}

Generate:
1. Overall performance summary
2. Strengths (list)
3. Weaknesses (list)
4. Specific mistake explanations
5. Industry-standard expected answers
6. Learning resources recommendations (MUST include YouTube search terms or video links)
7. Action plan for improvement

Provide response in JSON format with EXACT keys: "summary", "strengths", "weaknesses", "recommendations", "action_plan". 
Ensure "strengths" and "weaknesses" are clear, bullet-point style lists of strings based on the scores.
"recommendations" MUST be a list of strings, each containing a title and a valid YouTube search URL or direct link for that topic (e.g., "Learn Python Lists - https://www.youtube.com/results?search_query=python+lists+tutorial").
"action_plan" should be a single markdown string. IMPORTANT: Do NOT include real newlines in the string. Use \\n for line breaks. Parsing will fail otherwise.
"""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.5)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in feedback generation, using fallback")
            return self._fallback_feedback_generation(interview_data)
        
        try:
            import json
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                result = json.loads(json_str)
                # Validate required fields
                if 'summary' in result and 'strengths' in result:
                    return result
                else:
                    return self._fallback_feedback_generation(interview_data)
            else:
                print("DEBUG: JSON start/end not found in feedback response")
                return self._fallback_feedback_generation(interview_data)
        except Exception as e:
            print(f"DEBUG: Feedback JSON Parse Error: {e}")
            return self._fallback_feedback_generation(interview_data)
    
    def _fallback_feedback_generation(self, interview_data: Dict) -> Dict:
        """Fallback method for feedback generation when API fails"""
        mcq_score = interview_data.get('mcq_score', 0)
        coding_score = interview_data.get('coding_score', 0)
        verbal_score = interview_data.get('verbal_score', 0)
        overall = interview_data.get('overall_score', 0)
        
        # Generate basic feedback based on scores
        strengths = []
        weaknesses = []
        recommendations = []
        
        if mcq_score >= 70:
            strengths.append("Strong theoretical knowledge demonstrated in MCQ round")
        else:
            weaknesses.append("Need to strengthen fundamental concepts")
            recommendations.append("Review Core Programming Concepts - https://www.youtube.com/results?search_query=programming+fundamentals+tutorial")
        
        if coding_score >= 70:
            strengths.append("Good problem-solving and coding skills")
        else:
            weaknesses.append("Coding proficiency needs improvement")
            recommendations.append("Practice Data Structures & Algorithms - https://www.youtube.com/results?search_query=data+structures+algorithms+tutorial")
        
        if verbal_score >= 70:
            strengths.append("Excellent communication and presentation skills")
        else:
            weaknesses.append("Work on communication and articulation")
            recommendations.append("Improve Interview Skills - https://www.youtube.com/results?search_query=interview+communication+skills")
        
        if overall >= 70:
            summary = f"Congratulations! You scored {overall}% overall, demonstrating strong capabilities across multiple areas. Keep up the excellent work!"
        else:
            summary = f"You scored {overall}% overall. With focused practice in the identified areas, you can significantly improve your performance."
        
        return {
            "summary": summary,
            "strengths": strengths if strengths else ["Completed all interview rounds"],
            "weaknesses": weaknesses if weaknesses else ["Continue practicing to maintain skills"],
            "recommendations": recommendations if recommendations else [
                "General Interview Prep - https://www.youtube.com/results?search_query=technical+interview+preparation"
            ],
            "action_plan": "1. Review your weak areas\\n2. Practice coding problems daily\\n3. Study fundamental concepts\\n4. Take mock interviews"
        }

    
    def generate_managerial_question(self, context: Dict, conversation_history: List[Dict] = None, tone: str = 'friendly') -> str:
        """
        Generate managerial/behavioral interview question
        
        Args:
            context: User profile and interview context
            conversation_history: Previous Q&A
            tone: Interview tone - 'friendly' or 'strict'
        
        Returns:
            Generated managerial question
        """
        history_text = ""
        if conversation_history:
            history_text = "\n".join([
                f"Q: {item['question']}\nA: {item['answer']}"
                for item in conversation_history[-3:]
            ])
        
        tone_instructions = {
            'friendly': "You are a supportive manager assessing leadership and teamwork skills. Be encouraging.",
            'strict': "You are a senior manager evaluating decision-making and problem-solving. Be challenging."
        }
        
        system_prompt = tone_instructions.get(tone, tone_instructions['friendly'])
        
        prompt = f"""Generate a managerial/behavioral interview question:

Candidate Profile:
- Experience Level: {context.get('experience_level', 'Not specified')}
- Target Role: {context.get('target_role', 'Not specified')}

Previous Conversation:
{history_text if history_text else 'This is the start of the managerial round.'}

Focus on:
- Leadership and team management
- Conflict resolution
- Decision making under pressure
- Project management

INSTRUCTION:
1. You MUST reference specific details from the Candidate Profile (Projects, Experience, or Intro Context). 
2. Ask a behavioral question that forces them to reflect on THEIR specific experiences mentioned in resume/intro.
3. Be specific to their domain (e.g. if Developer, ask about dev conflict; if Sales, ask about client conflict).
4. Ensure the question is DIFFERENT from any previous questions in the history.
5. CONVERSATIONAL HANDLING: If the previous answer was "I don't know", "I'm not sure", or vague:
   - Start by acknowledging it kindly (e.g., "That's completely fine," or "No worries,").
   - Then ask a simpler or different question to help them feel comfortable.

Generate ONE short, concise behavioral/conversational question (max 20 words).
Do not include preamble, just the question."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]
        
        return self.generate_response(messages, temperature=0.8)
    
    def generate_learning_path(self, user_skills: Dict, weak_areas: List[str], target_role: str) -> Dict:
        """
        Generate personalized learning path based on skill gaps
        
        Args:
            user_skills: Current user skills
            weak_areas: Identified weak areas
            target_role: Target job role
        
        Returns:
            Structured learning path with resources
        """
        prompt = f"""Create a personalized learning path for:

Current Skills:
{user_skills}

Weak Areas:
{weak_areas}

Target Role: {target_role}

Generate a structured learning path with:
1. Priority skills to learn (ordered by importance)
2. For each skill:
   - Current level (Beginner/Intermediate/Advanced)
   - Target level
   - Estimated time to learn (in hours)
   - Learning resources (courses, books, practice platforms)
   - Milestones to track progress
3. Overall timeline (weeks/months)

Provide response in JSON format with keys: priority_skills, timeline_weeks, milestones"""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.4)
        
        try:
            import json
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                return json.loads(json_str)
            else:
                return {"raw_plan": response}
        except:
            return {"raw_plan": response}
    
    def detect_code_plagiarism(self, submitted_code: str, reference_codes: List[str] = None) -> Dict:
        """
        AI-powered plagiarism detection using Mistral AI
        
        Args:
            submitted_code: Code submitted by user
            reference_codes: Optional list of reference codes to compare against
        
        Returns:
            Plagiarism analysis with score and explanation
        """
        prompt = f"""Analyze this code for potential plagiarism and code quality:

Code to analyze:
```
{submitted_code}
```

Analyze and provide:
1. Plagiarism likelihood (0-100 score)
2. Code originality assessment
3. Common patterns detected (e.g., copied from online sources, tutorial code)
4. Code quality indicators
5. Suspicious elements (TODO comments, placeholder names, debug prints)

Provide response in JSON format with keys: plagiarism_score, is_plagiarized (true/false), originality_level, suspicious_patterns, quality_score, explanation
"""
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.3)
        
        try:
            import json
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                result = json.loads(json_str)
                
                # Ensure required fields
                if 'plagiarism_score' not in result:
                    result['plagiarism_score'] = 0
                if 'is_plagiarized' not in result:
                    result['is_plagiarized'] = result.get('plagiarism_score', 0) > 70
                
                return result
            else:
                return {
                    "plagiarism_score": 0,
                    "is_plagiarized": False,
                    "raw_analysis": response
                }
        except:
            return {
                "plagiarism_score": 0,
                "is_plagiarized": False,
                "raw_analysis": response
            }

    def generate_mcq_questions(self, context: Dict, count: int = 10) -> List[Dict]:
        """
        Generate distinct MCQ questions based on user profile
        """
        prompt = f"""Generate {count} multiple-choice interview questions (MCQs) for a candidate.
        
Candidate Profile:
- Role: {context.get('target_role', 'Software Engineer')}
- Skills: {context.get('skills', {}).get('technical_skills', [])}
- Experience: {context.get('experience_level', 'Junior')}

Requirements:
1. Questions should strictly assess the skills and role mentioned.
2. Difficulty should be mix of Easy (30%), Medium (50%), Hard (20%).
3. Provide response in STRICT JSON format as a list of objects.
4. JSON Structure for each question:
{{
    "id": "unique_id_string",
    "question": "Question text here?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct_answer": "Option A",
    "difficulty": "Easy/Medium/Hard",
    "category": "Topic Name"
}}
5. Ensure options are distinct and plausible.
"""
        
        messages = [{"role": "user", "content": prompt}]
        
        response = self.generate_response(messages, temperature=0.7)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in MCQ generation, using fallback: {response}")
            return self._fallback_mcq_generation(context, count)
        
        try:
            import json
            import uuid
            # Clean potential markdown
            clean_response = response.replace('```json', '').replace('```', '').strip()
            
            # Find list start/end
            start_idx = clean_response.find('[')
            end_idx = clean_response.rfind(']') + 1
            
            if start_idx != -1:
                questions = json.loads(clean_response[start_idx:end_idx])
                
                # Post-process to ensure IDs and structure
                for q in questions:
                    if 'id' not in q:
                        q['id'] = str(uuid.uuid4())[:8]
                
                # Validate we got questions
                if len(questions) > 0:
                    return questions
                else:
                    return self._fallback_mcq_generation(context, count)
            return self._fallback_mcq_generation(context, count)
        except Exception as e:
            print(f"Error generating MCQs: {e}")
            return self._fallback_mcq_generation(context, count)
    
    def _fallback_mcq_generation(self, context: Dict, count: int = 10) -> List[Dict]:
        """Fallback method to generate MCQ questions when API fails"""
        import uuid
        
        # Predefined MCQ question bank
        question_bank = [
            {
                "question": "What is the time complexity of binary search?",
                "options": ["O(n)", "O(log n)", "O(n²)", "O(1)"],
                "correct_answer": "O(log n)",
                "difficulty": "Easy",
                "category": "Algorithms"
            },
            {
                "question": "Which data structure uses LIFO (Last In First Out)?",
                "options": ["Queue", "Stack", "Array", "Linked List"],
                "correct_answer": "Stack",
                "difficulty": "Easy",
                "category": "Data Structures"
            },
            {
                "question": "What does SQL stand for?",
                "options": ["Structured Query Language", "Simple Query Language", "Standard Query Language", "System Query Language"],
                "correct_answer": "Structured Query Language",
                "difficulty": "Easy",
                "category": "Database"
            },
            {
                "question": "Which of the following is NOT a programming paradigm?",
                "options": ["Object-Oriented", "Functional", "Procedural", "Circular"],
                "correct_answer": "Circular",
                "difficulty": "Medium",
                "category": "Programming Concepts"
            },
            {
                "question": "What is the purpose of a constructor in OOP?",
                "options": ["To destroy objects", "To initialize objects", "To copy objects", "To compare objects"],
                "correct_answer": "To initialize objects",
                "difficulty": "Easy",
                "category": "OOP"
            },
            {
                "question": "Which HTTP method is used to update a resource?",
                "options": ["GET", "POST", "PUT", "DELETE"],
                "correct_answer": "PUT",
                "difficulty": "Medium",
                "category": "Web Development"
            },
            {
                "question": "What is the main advantage of using Git?",
                "options": ["Faster code execution", "Version control", "Better UI design", "Automatic testing"],
                "correct_answer": "Version control",
                "difficulty": "Easy",
                "category": "Tools"
            },
            {
                "question": "In Python, what does the 'self' keyword represent?",
                "options": ["The class itself", "The current instance", "The parent class", "A static method"],
                "correct_answer": "The current instance",
                "difficulty": "Medium",
                "category": "Python"
            },
            {
                "question": "What is a REST API?",
                "options": ["A database system", "An architectural style for web services", "A programming language", "A testing framework"],
                "correct_answer": "An architectural style for web services",
                "difficulty": "Medium",
                "category": "Web Development"
            },
            {
                "question": "Which of these is a NoSQL database?",
                "options": ["MySQL", "PostgreSQL", "MongoDB", "Oracle"],
                "correct_answer": "MongoDB",
                "difficulty": "Easy",
                "category": "Database"
            },
            {
                "question": "What does CSS stand for?",
                "options": ["Cascading Style Sheets", "Computer Style Sheets", "Creative Style Sheets", "Colorful Style Sheets"],
                "correct_answer": "Cascading Style Sheets",
                "difficulty": "Easy",
                "category": "Web Development"
            },
            {
                "question": "What is the purpose of Docker?",
                "options": ["Code editing", "Containerization", "Database management", "UI design"],
                "correct_answer": "Containerization",
                "difficulty": "Medium",
                "category": "DevOps"
            },
            {
                "question": "Which sorting algorithm has the best average-case time complexity?",
                "options": ["Bubble Sort", "Merge Sort", "Selection Sort", "Insertion Sort"],
                "correct_answer": "Merge Sort",
                "difficulty": "Medium",
                "category": "Algorithms"
            },
            {
                "question": "What is polymorphism in OOP?",
                "options": ["Multiple inheritance", "Ability to take multiple forms", "Data hiding", "Code reusability"],
                "correct_answer": "Ability to take multiple forms",
                "difficulty": "Medium",
                "category": "OOP"
            },
            {
                "question": "What is the main purpose of unit testing?",
                "options": ["Test entire application", "Test individual components", "Test user interface", "Test database"],
                "correct_answer": "Test individual components",
                "difficulty": "Easy",
                "category": "Testing"
            }
        ]
        
        # Select random questions
        import random
        selected = random.sample(question_bank, min(count, len(question_bank)))
        
        # Add IDs
        for q in selected:
            q['id'] = str(uuid.uuid4())[:8]
        
        return selected

    def generate_conversational_question(self, context: Dict, conversation_history: List[Dict], count: int) -> str:
        """
        Generate the next conversational question based on history and resume.
        Dynamically adapts flow: Intro -> Project/Experience -> Deep Dive -> Conclusion.
        """
        history_text = ""
        if conversation_history:
            history_text = "\\n".join([
                f"Q: {item['question']}\\nA: {item['answer']}"
                for item in conversation_history
            ])
        
        # Determine interview phase based on count
        if count == 999:
            # Special conclusion phase - generate verbal feedback with score
            phase_instruction = """This is the CONCLUSION of the interview. Generate warm, encouraging verbal feedback that:
1. Thanks the candidate for their time
2. Mentions their performance score out of 100 (calculate based on conversation quality)
3. Provides 1-2 sentences of constructive feedback
4. Ends with an encouraging note
Keep it concise (max 60 words) and conversational for text-to-speech."""
        elif count == 0:
            phase_instruction = "This is the very start. Ask them to introduce themselves briefly."
        elif count <= 2:
            phase_instruction = "Early phase. Ask a specific question about a project or skill from their resume. Dig deeper."
        elif count <= 5:
            phase_instruction = "Mid phase. Ask a behavioral or scenario-based question related to their experience."
        else:
            phase_instruction = "Conclusion phase. Ask a final wrapping-up question or if they have anything else to add."

        prompt = f"""You are an expert AI Interviewer conducting a professional voice interview.
        
Candidate Profile:
- Name: {context.get('name', 'Candidate')}
- Role: {context.get('target_role', 'Software Engineer')}
- Skills: {context.get('skills', {})}
- Experience: {context.get('experience_level', 'Not specified')}

Resume Summary:
{context.get('resume_text', '')[:500]}...

Interview History (So Far):
{history_text if history_text else "None yet."}

Current Phase instruction: {phase_instruction}

YOUR GOAL:
1. Generate the NEXT question to ask the candidate.
2. Be natural, conversational, and specific.
3. If the user said "I don't know" or gave a weak answer previously, acknowledge it kindly and move to a different topic.
4. If the user asks a question (e.g., "How was my answer?", "Can you explain?"), ANSWER it briefly first, THEN ask the next interview question.
5. If the user gave a great answer, ask a follow-up or move to related topic.
6. DO NOT repeat questions asked in history.
7. Keep the question SHORT (max 30 words) so it's easy to listen to.

Generate ONLY the response text (Answer + Next Question). No "Here is the question:" prefix."""

        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.generate_response(messages, temperature=0.7)
        
        # Check if response is an error
        if response.startswith("Error:"):
            print(f"Mistral API error in conversational question, using fallback")
            return self._fallback_conversational_question(context, conversation_history, count)
        
        # Validate response is not empty
        if not response or len(response.strip()) < 10:
            return self._fallback_conversational_question(context, conversation_history, count)
        
        return response
    
    def _fallback_conversational_question(self, context: Dict, conversation_history: List[Dict], count: int) -> str:
        """Fallback method for conversational questions when API fails"""
        
        # Conclusion phase
        if count == 999:
            return "Thank you so much for your time today! Based on our conversation, you scored 75 out of 100. You showed good technical knowledge and communication skills. Keep practicing and you'll do great in your interviews. Best of luck!"
        
        # Introduction
        if count == 0:
            return "Hello! I'm your AI interviewer. Please start by introducing yourself briefly - tell me about your background and experience."
        
        # Default questions based on phase
        fallback_questions = [
            "Tell me about a challenging project you've worked on recently.",
            "What programming languages are you most comfortable with and why?",
            "Can you describe your experience with teamwork and collaboration?",
            "How do you approach problem-solving when faced with a difficult bug?",
            "What motivates you in your work as a developer?",
            "Tell me about a time you had to learn a new technology quickly.",
            "What's your experience with version control systems like Git?",
            "How do you stay updated with new technologies and industry trends?"
        ]
        
        # Use count to select question, ensuring we don't go out of bounds
        # count starts at 1 for first real question (after intro at count 0)
        question_index = min(count - 1, len(fallback_questions) - 1)
        
        # Ensure we always have a valid index
        if question_index < 0:
            question_index = 0
        
        return fallback_questions[question_index]
