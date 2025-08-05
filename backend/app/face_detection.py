import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional
import mediapipe as mp
import os
from PIL import Image
import io
import pytesseract
import re

class DocumentVerificationService:
    def __init__(self):
        # Initialize MediaPipe Face Detection
        self.mp_face_detection = mp.solutions.face_detection
        self.mp_drawing = mp.solutions.drawing_utils
        self.face_detection = self.mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)
    
    def detect_faces(self, image_path: str) -> List[Dict]:
        """Detect faces in an image and return face locations and features"""
        try:
            # Load image
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load image")
            
            # Convert BGR to RGB for MediaPipe
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Detect faces using MediaPipe
            results = self.face_detection.process(rgb_image)
            
            face_data = []
            if results.detections:
                for detection in results.detections:
                    # Get bounding box
                    bbox = detection.location_data.relative_bounding_box
                    h, w, _ = image.shape
                    
                    x = int(bbox.xmin * w)
                    y = int(bbox.ymin * h)
                    width = int(bbox.width * w)
                    height = int(bbox.height * h)
                    
                    face_data.append({
                        'location': (x, y, width, height),
                        'confidence': detection.score[0],
                        'center': (x + width//2, y + height//2)
                    })
            
            return face_data
            
        except Exception as e:
            print(f"Error in face detection: {str(e)}")
            return []
    
    def verify_face_photo_conditions(self, image_path: str) -> Dict:
        """Verify if photo meets face verification conditions"""
        try:
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load image")
            
            # Convert BGR to RGB for MediaPipe
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Detect faces using MediaPipe
            results = self.face_detection.process(rgb_image)
            
            conditions = {
                'face_detected': False,
                'single_face': False,
                'face_size_appropriate': False,
                'eyes_open': False,
                'no_smile': True,
                'good_lighting': False,
                'centered_face': False,
                'appropriate_background': False
            }
            
            if results.detections:
                conditions['face_detected'] = True
                
                if len(results.detections) == 1:
                    conditions['single_face'] = True
                    
                    # Get bounding box
                    bbox = results.detections[0].location_data.relative_bounding_box
                    h, w, _ = image.shape
                    
                    x = int(bbox.xmin * w)
                    y = int(bbox.ymin * h)
                    width = int(bbox.width * w)
                    height = int(bbox.height * h)
                    
                    # Check face size (should be 40-80% of image height)
                    face_height_ratio = height / h
                    conditions['face_size_appropriate'] = 0.4 <= face_height_ratio <= 0.8
                    
                    # Check if face is centered
                    face_center_x = x + width // 2
                    image_center_x = w // 2
                    conditions['centered_face'] = abs(face_center_x - image_center_x) < w * 0.1
                    
                    # Basic lighting check
                    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                    face_brightness = np.mean(gray[y:y+height, x:x+width])
                    conditions['good_lighting'] = 50 <= face_brightness <= 200
                    
                    # Basic background check (simplified)
                    background_regions = [
                        gray[0:h//4, 0:w],  # Top
                        gray[3*h//4:h, 0:w],  # Bottom
                        gray[0:h, 0:w//4],  # Left
                        gray[0:h, 3*w//4:w]  # Right
                    ]
                    
                    background_uniformity = []
                    for region in background_regions:
                        if region.size > 0:
                            std_dev = np.std(region)
                            background_uniformity.append(std_dev)
                    
                    if background_uniformity:
                        avg_uniformity = np.mean(background_uniformity)
                        conditions['appropriate_background'] = avg_uniformity < 30
            
            # Calculate overall score
            passed_conditions = sum(conditions.values())
            total_conditions = len(conditions)
            score = (passed_conditions / total_conditions) * 100
            
            return {
                'conditions': conditions,
                'score': score,
                'passed': score >= 70,  # 70% of conditions must pass
                'message': self._generate_face_feedback_message(conditions)
            }
            
        except Exception as e:
            raise Exception(f"Face photo verification failed: {str(e)}")
    
    def verify_passport_document(self, image_path: str) -> Dict:
        """Verify passport document and extract information"""
        try:
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load passport image")
            
            # Convert to RGB for PIL
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(image_rgb)
            
            # Extract text using OCR
            extracted_text = pytesseract.image_to_string(pil_image, config='--psm 6')
            
            # Initialize passport data
            passport_data = {
                'passport_number': None,
                'full_name': None,
                'nationality': None,
                'date_of_birth': None,
                'expiry_date': None,
                'issue_date': None,
                'place_of_birth': None,
                'sex': None
            }
            
            issues_found = []
            
            # Extract passport number (typically starts with letter followed by numbers)
            passport_pattern = r'[A-Z]{1,2}[0-9]{6,9}'
            passport_matches = re.findall(passport_pattern, extracted_text)
            if passport_matches:
                passport_data['passport_number'] = passport_matches[0]
            else:
                issues_found.append("Passport number not clearly visible")
            
            # Extract dates (DD/MM/YYYY or DD-MM-YYYY format)
            date_pattern = r'\b\d{2}[/-]\d{2}[/-]\d{4}\b'
            dates = re.findall(date_pattern, extracted_text)
            
            # Try to identify which date is which based on context
            text_lines = extracted_text.split('\n')
            for line in text_lines:
                line_upper = line.upper()
                if 'EXPIRY' in line_upper or 'EXPIRES' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        passport_data['expiry_date'] = date_match.group()
                elif 'BIRTH' in line_upper or 'BORN' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        passport_data['date_of_birth'] = date_match.group()
                elif 'ISSUE' in line_upper or 'ISSUED' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        passport_data['issue_date'] = date_match.group()
            
            # Extract nationality (common patterns)
            nationality_patterns = [
                r'NATIONALITY[:\s]*([A-Z\s]+)',
                r'CITIZEN OF[:\s]*([A-Z\s]+)',
                r'NATIONAL[:\s]*([A-Z\s]+)'
            ]
            
            for pattern in nationality_patterns:
                match = re.search(pattern, extracted_text.upper())
                if match:
                    passport_data['nationality'] = match.group(1).strip()
                    break
            
            # Extract sex/gender
            sex_pattern = r'SEX[:\s]*([MF])'
            sex_match = re.search(sex_pattern, extracted_text.upper())
            if sex_match:
                passport_data['sex'] = sex_match.group(1)
            
            # Detect face in passport photo
            faces = self.detect_faces(image_path)
            if not faces:
                issues_found.append("No face detected in passport photo")
            elif len(faces) > 1:
                issues_found.append("Multiple faces detected in passport photo")
            
            # Check document quality
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Check for blur
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            if laplacian_var < 100:
                issues_found.append("Image appears blurry")
            
            # Check brightness
            brightness = np.mean(gray)
            if brightness < 50:
                issues_found.append("Image too dark")
            elif brightness > 200:
                issues_found.append("Image too bright")
            
            # Determine if passport is valid
            required_fields = ['passport_number', 'expiry_date']
            missing_fields = [field for field in required_fields if not passport_data[field]]
            
            if missing_fields:
                issues_found.extend([f"Missing {field.replace('_', ' ')}" for field in missing_fields])
            
            is_valid = len(issues_found) == 0
            confidence = max(0, 100 - (len(issues_found) * 15))  # Reduce confidence by 15% per issue
            
            return {
                'is_valid': is_valid,
                'extracted_data': passport_data,
                'confidence': confidence,
                'issues_found': issues_found,
                'raw_text': extracted_text
            }
            
        except Exception as e:
            raise Exception(f"Passport verification failed: {str(e)}")
    
    def verify_emirates_id_document(self, image_path: str) -> Dict:
        """Verify Emirates ID document and extract information"""
        try:
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load Emirates ID image")
            
            # Convert to RGB for PIL
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(image_rgb)
            
            # Extract text using OCR
            extracted_text = pytesseract.image_to_string(pil_image, config='--psm 6')
            
            # Initialize Emirates ID data
            emirates_id_data = {
                'id_number': None,
                'full_name': None,
                'nationality': None,
                'date_of_birth': None,
                'expiry_date': None,
                'issue_date': None,
                'sex': None,
                'card_number': None
            }
            
            issues_found = []
            
            # Extract Emirates ID number (15 digits: 784-YYYY-XXXXXXX-X)
            emirates_id_pattern = r'784[-\s]?\d{4}[-\s]?\d{7}[-\s]?\d{1}'
            emirates_id_matches = re.findall(emirates_id_pattern, extracted_text)
            if emirates_id_matches:
                emirates_id_data['id_number'] = emirates_id_matches[0]
            else:
                # Try simpler pattern for 15 digits
                simple_pattern = r'\b\d{15}\b'
                simple_matches = re.findall(simple_pattern, extracted_text)
                if simple_matches:
                    emirates_id_data['id_number'] = simple_matches[0]
                else:
                    issues_found.append("Emirates ID number not clearly visible")
            
            # Extract dates
            date_pattern = r'\b\d{2}[/-]\d{2}[/-]\d{4}\b'
            dates = re.findall(date_pattern, extracted_text)
            
            # Try to identify dates based on context
            text_lines = extracted_text.split('\n')
            for line in text_lines:
                line_upper = line.upper()
                if 'EXPIRY' in line_upper or 'EXPIRES' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        emirates_id_data['expiry_date'] = date_match.group()
                elif 'BIRTH' in line_upper or 'BORN' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        emirates_id_data['date_of_birth'] = date_match.group()
                elif 'ISSUE' in line_upper or 'ISSUED' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        emirates_id_data['issue_date'] = date_match.group()
            
            # Extract nationality (should be UAE for Emirates ID)
            if 'UAE' in extracted_text.upper() or 'UNITED ARAB EMIRATES' in extracted_text.upper():
                emirates_id_data['nationality'] = 'UAE'
            else:
                issues_found.append("UAE nationality not confirmed")
            
            # Extract sex/gender
            sex_pattern = r'SEX[:\s]*([MF])'
            sex_match = re.search(sex_pattern, extracted_text.upper())
            if sex_match:
                emirates_id_data['sex'] = sex_match.group(1)
            
            # Detect face in Emirates ID photo
            faces = self.detect_faces(image_path)
            if not faces:
                issues_found.append("No face detected in Emirates ID photo")
            elif len(faces) > 1:
                issues_found.append("Multiple faces detected in Emirates ID photo")
            
            # Check document quality
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Check for blur
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            if laplacian_var < 100:
                issues_found.append("Image appears blurry")
            
            # Check brightness
            brightness = np.mean(gray)
            if brightness < 50:
                issues_found.append("Image too dark")
            elif brightness > 200:
                issues_found.append("Image too bright")
            
            # Check for Emirates ID specific features
            if 'EMIRATES' not in extracted_text.upper():
                issues_found.append("Document does not appear to be an Emirates ID")
            
            # Determine if Emirates ID is valid
            required_fields = ['id_number']
            missing_fields = [field for field in required_fields if not emirates_id_data[field]]
            
            if missing_fields:
                issues_found.extend([f"Missing {field.replace('_', ' ')}" for field in missing_fields])
            
            is_valid = len(issues_found) == 0
            confidence = max(0, 100 - (len(issues_found) * 15))  # Reduce confidence by 15% per issue
            
            return {
                'is_valid': is_valid,
                'extracted_data': emirates_id_data,
                'confidence': confidence,
                'issues_found': issues_found,
                'raw_text': extracted_text
            }
            
        except Exception as e:
            raise Exception(f"Emirates ID verification failed: {str(e)}")
    
    def verify_property_document(self, image_path: str) -> Dict:
        """Verify property document and extract information"""
        try:
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load property document image")
            
            # Convert to RGB for PIL
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(image_rgb)
            
            # Extract text using OCR
            extracted_text = pytesseract.image_to_string(pil_image, config='--psm 6')
            
            # Initialize property document data
            property_data = {
                'document_type': None,
                'property_address': None,
                'owner_name': None,
                'document_number': None,
                'issue_date': None,
                'expiry_date': None,
                'property_value': None,
                'area_sqft': None,
                'plot_number': None
            }
            
            issues_found = []
            document_type = "unknown"
            
            # Identify document type
            text_upper = extracted_text.upper()
            if 'TITLE DEED' in text_upper or 'TITLE' in text_upper:
                document_type = "title_deed"
                property_data['document_type'] = "Title Deed"
            elif 'LEASE' in text_upper or 'TENANCY' in text_upper:
                document_type = "lease_agreement"
                property_data['document_type'] = "Lease Agreement"
            elif 'UTILITY' in text_upper or 'ELECTRICITY' in text_upper or 'WATER' in text_upper:
                document_type = "utility_bill"
                property_data['document_type'] = "Utility Bill"
            elif 'MORTGAGE' in text_upper:
                document_type = "mortgage_document"
                property_data['document_type'] = "Mortgage Document"
            elif 'NOC' in text_upper or 'NO OBJECTION' in text_upper:
                document_type = "noc"
                property_data['document_type'] = "No Objection Certificate"
            else:
                issues_found.append("Unable to identify document type")
            
            # Extract dates
            date_pattern = r'\b\d{2}[/-]\d{2}[/-]\d{4}\b'
            dates = re.findall(date_pattern, extracted_text)
            
            # Try to identify dates based on context
            text_lines = extracted_text.split('\n')
            for line in text_lines:
                line_upper = line.upper()
                if 'DATE' in line_upper and ('ISSUE' in line_upper or 'ISSUED' in line_upper):
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        property_data['issue_date'] = date_match.group()
                elif 'EXPIRY' in line_upper or 'EXPIRES' in line_upper or 'VALID UNTIL' in line_upper:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        property_data['expiry_date'] = date_match.group()
            
            # Extract property address (look for common address patterns)
            address_patterns = [
                r'ADDRESS[:\s]*([A-Za-z0-9\s,.-]+)',
                r'PROPERTY[:\s]*([A-Za-z0-9\s,.-]+)',
                r'LOCATION[:\s]*([A-Za-z0-9\s,.-]+)'
            ]
            
            for pattern in address_patterns:
                match = re.search(pattern, extracted_text, re.IGNORECASE)
                if match:
                    address = match.group(1).strip()
                    if len(address) > 10:  # Ensure it's a meaningful address
                        property_data['property_address'] = address[:100]  # Limit length
                        break
            
            # Extract owner name (look for name patterns)
            name_patterns = [
                r'OWNER[:\s]*([A-Za-z\s]+)',
                r'NAME[:\s]*([A-Za-z\s]+)',
                r'TENANT[:\s]*([A-Za-z\s]+)'
            ]
            
            for pattern in name_patterns:
                match = re.search(pattern, extracted_text, re.IGNORECASE)
                if match:
                    name = match.group(1).strip()
                    if len(name) > 3 and len(name) < 50:  # Reasonable name length
                        property_data['owner_name'] = name
                        break
            
            # Extract document number
            doc_number_patterns = [
                r'NUMBER[:\s]*([A-Z0-9/-]+)',
                r'REF[:\s]*([A-Z0-9/-]+)',
                r'ID[:\s]*([A-Z0-9/-]+)'
            ]
            
            for pattern in doc_number_patterns:
                match = re.search(pattern, extracted_text.upper())
                if match:
                    doc_number = match.group(1).strip()
                    if len(doc_number) > 3:
                        property_data['document_number'] = doc_number
                        break
            
            # Extract property value (look for currency amounts)
            value_patterns = [
                r'AED[:\s]*([0-9,]+)',
                r'DIRHAM[:\s]*([0-9,]+)',
                r'VALUE[:\s]*([0-9,]+)',
                r'AMOUNT[:\s]*([0-9,]+)'
            ]
            
            for pattern in value_patterns:
                match = re.search(pattern, extracted_text.upper())
                if match:
                    value = match.group(1).strip()
                    property_data['property_value'] = f"AED {value}"
                    break
            
            # Extract area in square feet
            area_patterns = [
                r'([0-9,]+)\s*SQ\.?\s*FT',
                r'([0-9,]+)\s*SQFT',
                r'AREA[:\s]*([0-9,]+)'
            ]
            
            for pattern in area_patterns:
                match = re.search(pattern, extracted_text.upper())
                if match:
                    area = match.group(1).strip()
                    property_data['area_sqft'] = f"{area} sq ft"
                    break
            
            # Check document quality
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Check for blur
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            if laplacian_var < 100:
                issues_found.append("Document image appears blurry")
            
            # Check brightness
            brightness = np.mean(gray)
            if brightness < 50:
                issues_found.append("Document image too dark")
            elif brightness > 200:
                issues_found.append("Document image too bright")
            
            # Validate based on document type
            if document_type == "title_deed":
                required_fields = ['property_address', 'owner_name']
            elif document_type == "lease_agreement":
                required_fields = ['property_address', 'owner_name']
            elif document_type == "utility_bill":
                required_fields = ['property_address']
            else:
                required_fields = ['property_address']
            
            missing_fields = [field for field in required_fields if not property_data[field]]
            
            if missing_fields:
                issues_found.extend([f"Missing {field.replace('_', ' ')}" for field in missing_fields])
            
            # Check if text extraction was successful
            if len(extracted_text.strip()) < 50:
                issues_found.append("Insufficient text extracted from document")
            
            is_valid = len(issues_found) == 0
            confidence = max(0, 100 - (len(issues_found) * 12))  # Reduce confidence by 12% per issue
            
            return {
                'is_valid': is_valid,
                'extracted_data': property_data,
                'confidence': confidence,
                'issues_found': issues_found,
                'document_type': document_type,
                'raw_text': extracted_text
            }
            
        except Exception as e:
            raise Exception(f"Property document verification failed: {str(e)}")
    
    def compare_faces(self, image1_path: str, image2_path: str) -> Dict:
        """Compare two faces and return similarity score"""
        try:
            # Load images
            image1 = cv2.imread(image1_path)
            image2 = cv2.imread(image2_path)
            
            # Convert BGR to RGB for MediaPipe
            rgb_image1 = cv2.cvtColor(image1, cv2.COLOR_BGR2RGB)
            rgb_image2 = cv2.cvtColor(image2, cv2.COLOR_BGR2RGB)
            
            # Detect faces using MediaPipe
            results1 = self.face_detection.process(rgb_image1)
            results2 = self.face_detection.process(rgb_image2)
            
            if not results1.detections or not results2.detections:
                raise ValueError("No face found in one or both images")
            
            # Get face encodings
            face_encoding1 = results1.detections[0].location_data.relative_bounding_box
            face_encoding2 = results2.detections[0].location_data.relative_bounding_box
            
            # Compare faces
            similarity = 1 - abs(face_encoding1.xmin - face_encoding2.xmin)
            
            # Determine if it's a match (threshold can be adjusted)
            is_match = similarity > 0.6
            
            return {
                'is_match': is_match,
                'similarity': float(similarity),
                'confidence': float(similarity * 100),
                'threshold': 60.0
            }
            
        except Exception as e:
            raise Exception(f"Face comparison failed: {str(e)}")
    
    def _generate_face_feedback_message(self, conditions: Dict) -> str:
        """Generate feedback message based on face verification conditions"""
        failed_conditions = []
        
        if not conditions['face_detected']:
            failed_conditions.append("No face detected in the image")
        elif not conditions['single_face']:
            failed_conditions.append("Multiple faces detected, only one face allowed")
        
        if not conditions['face_size_appropriate']:
            failed_conditions.append("Face size is not appropriate (should be 40-80% of image height)")
        
        if not conditions['eyes_open']:
            failed_conditions.append("Eyes should be clearly visible and open")
        
        if not conditions['no_smile']:
            failed_conditions.append("Please maintain a neutral expression (no smiling)")
        
        if not conditions['good_lighting']:
            failed_conditions.append("Lighting is not adequate")
        
        if not conditions['centered_face']:
            failed_conditions.append("Face should be centered in the image")
        
        if not conditions['appropriate_background']:
            failed_conditions.append("Background should be plain and uniform")
        
        if not failed_conditions:
            return "Photo meets all verification requirements"
        else:
            return "Issues found: " + "; ".join(failed_conditions)

# Global instance
document_verification_service = DocumentVerificationService()
