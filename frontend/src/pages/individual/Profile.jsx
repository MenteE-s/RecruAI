import { useState, useEffect } from "react";
import { FiChevronDown } from "react-icons/fi";
import DashboardLayout from "../../components/layout/DashboardLayout";
import IndividualNavbar from "../../components/layout/IndividualNavbar";
import { getCurrentUser } from "../../utils/auth";
import { api } from "../../utils/apiClient";


import ProfileBanner from "./components/ProfileBanner";
import ProfileSidebar from "./components/ProfileSidebar";
import ProfileTabs, { profileSectionTabs, profileSectionIcons } from "./components/ProfileTabs";
import AboutSection from "./components/sections/AboutSection";
import ExperienceSection from "./components/sections/ExperienceSection";
import EducationSection from "./components/sections/EducationSection";
import SkillsSection from "./components/sections/SkillsSection";
import ProjectsSection from "./components/sections/ProjectsSection";
import PublicationsSection from "./components/sections/PublicationsSection";
import AwardsSection from "./components/sections/AwardsSection";
import CertificationsSection from "./components/sections/CertificationsSection";
import LanguagesSection from "./components/sections/LanguagesSection";
import VolunteerSection from "./components/sections/VolunteerSection";
import ReferencesSection from "./components/sections/ReferencesSection";
import HobbiesSection from "./components/sections/HobbiesSection";
import MembershipsSection from "./components/sections/MembershipsSection";
import PatentsSection from "./components/sections/PatentsSection";
import CoursesSection from "./components/sections/CoursesSection";
import SocialSection from "./components/sections/SocialSection";
import AchievementsSection from "./components/sections/AchievementsSection";
import ConferencesSection from "./components/sections/ConferencesSection";
import SpeakingSection from "./components/sections/SpeakingSection";
import LicensesSection from "./components/sections/LicensesSection";
import ItemModal from "./components/ItemModal";
import PersonalInfoModal from "./components/PersonalInfoModal";
import AboutModal from "./components/AboutModal";
import Modal from "./components/Modal";

// Re-export formatDate for section components
export const formatDate = (dateString, format = "year") => {
  if (!dateString) return "";
  const date = new Date(dateString);
  if (isNaN(date.getTime())) return "";
  switch (format) {
    case "full":
      return date.toLocaleDateString();
    case "year":
    default:
      return date.getFullYear().toString();
  }
};

export default function Profile() {

  const [profileData, setProfileData] = useState({
    about: { summary: "" },
    experiences: [],
    educations: [],
    skills: [],
    projects: [],
    publications: [],
    awards: [],
    certifications: [],
    languages: [],
    volunteerExperiences: [],
    references: [],
    hobbyInterests: [],
    professionalMemberships: [],
    patents: [],
    courseTrainings: [],
    socialMediaLinks: [],
    keyAchievements: [],
    conferences: [],
    speakingEngagements: [],
    licenses: [],
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(null);
  const [userData, setUserData] = useState(null);
  const [uploadingProfilePicture, setUploadingProfilePicture] = useState(false);
  const [uploadingBanner, setUploadingBanner] = useState(false);
  const [activeTab, setActiveTab] = useState("about");

  useEffect(() => {
    const loadUserData = async () => {
      try {
        // Shared cache: reuses the /me this session already fetched.
        const user = await getCurrentUser();
        if (user) setUserData(user);
      } catch (error) {
        console.error("Error loading user data:", error);
      }
    };

    const loadProfileData = async () => {
      try {
        const [
          aboutData, expData, eduData, skillsData, projectsData,
          pubData, awardsData, certData, langData, volData,
          refData, hobbyData, pmData, patentData, courseData,
          socialData, keyAchData, confData, speakData, licData,
        ] = await Promise.all([
          api.get("/api/profile/sections").catch(() => ({ sections: [] })),
          api.get("/api/profile/experiences").catch(() => ({ experiences: [] })),
          api.get("/api/profile/educations").catch(() => ({ educations: [] })),
          api.get("/api/profile/skills").catch(() => ({ skills: [] })),
          api.get("/api/profile/projects").catch(() => ({ projects: [] })),
          api.get("/api/profile/publications").catch(() => ({ publications: [] })),
          api.get("/api/profile/awards").catch(() => ({ awards: [] })),
          api.get("/api/profile/certifications").catch(() => ({ certifications: [] })),
          api.get("/api/profile/languages").catch(() => ({ languages: [] })),
          api.get("/api/profile/volunteer-experiences").catch(() => ({ volunteer_experiences: [] })),
          api.get("/api/profile/references").catch(() => ({ references: [] })),
          api.get("/api/profile/hobby-interests").catch(() => ({ hobby_interests: [] })),
          api.get("/api/profile/professional-memberships").catch(() => ({ professional_memberships: [] })),
          api.get("/api/profile/patents").catch(() => ({ patents: [] })),
          api.get("/api/profile/course-trainings").catch(() => ({ course_trainings: [] })),
          api.get("/api/profile/social-media-links").catch(() => ({ social_media_links: [] })),
          api.get("/api/profile/key-achievements").catch(() => ({ key_achievements: [] })),
          api.get("/api/profile/conferences").catch(() => ({ conferences: [] })),
          api.get("/api/profile/speaking-engagements").catch(() => ({ speaking_engagements: [] })),
          api.get("/api/profile/licenses").catch(() => ({ licenses: [] })),
        ]);

        setProfileData({
          about: aboutData.sections?.find((s) => s.section_type === "about")?.section_data || { summary: "" },
          experiences: expData.experiences || [],
          educations: eduData.educations || [],
          skills: skillsData.skills || [],
          projects: projectsData.projects || [],
          publications: pubData.publications || [],
          awards: awardsData.awards || [],
          certifications: certData.certifications || [],
          languages: langData.languages || [],
          volunteerExperiences: volData.volunteer_experiences || [],
          references: refData.references || [],
          hobbyInterests: hobbyData.hobby_interests || [],
          professionalMemberships: pmData.professional_memberships || [],
          patents: patentData.patents || [],
          courseTrainings: courseData.course_trainings || [],
          socialMediaLinks: socialData.social_media_links || [],
          keyAchievements: keyAchData.key_achievements || [],
          conferences: confData.conferences || [],
          speakingEngagements: speakData.speaking_engagements || [],
          licenses: licData.licenses || [],
        });
      } catch (error) {
        console.error("Error loading profile data:", error);
        setError("Failed to load profile data");
      } finally {
        setLoading(false);
      }
    };

    loadUserData();
    loadProfileData();
  }, []);

  const addItem = (sectionType) => setEditingItem({ type: sectionType, data: null });
  const editItem = (sectionType, item, index) => setEditingItem({ type: sectionType, data: item, index });
  const removeItem = (sectionType, index) => setShowDeleteConfirm({ type: sectionType, index });

  const confirmDelete = async () => {
    if (!showDeleteConfirm) return;
    const { type, index } = showDeleteConfirm;
    const item = profileData[type][index];

    if (!item?.id) {
      setProfileData((prev) => ({ ...prev, [type]: prev[type].filter((_, i) => i !== index) }));
      setShowDeleteConfirm(null);
      return;
    }

    const endpointMap = {
      experiences: "experiences", educations: "educations", skills: "skills",
      projects: "projects", publications: "publications", awards: "awards",
      certifications: "certifications", languages: "languages",
      volunteerExperiences: "volunteer-experiences", references: "references",
      hobbyInterests: "hobby-interests", professionalMemberships: "professional-memberships",
      patents: "patents", courseTrainings: "course-trainings",
      socialMediaLinks: "social-media-links", keyAchievements: "key-achievements",
      conferences: "conferences", speakingEngagements: "speaking-engagements",
      licenses: "licenses",
    };

    try {
      const endpoint = `/api/profile/${endpointMap[type]}/${item.id}`;
      await api.del(endpoint);
      setProfileData((prev) => ({ ...prev, [type]: prev[type].filter((_, i) => i !== index) }));
      setShowDeleteConfirm(null);
    } catch (error) {
      console.error("Error deleting item:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to delete item");
    }
  };

  const saveItem = async (itemData) => {
    if (!editingItem) return;
    setSaving(true);
    setError(null);

    try {
      const { type, data: existingItem } = editingItem;
      const apiType = type.replace(/([a-z])([A-Z])/g, "$1-$2").toLowerCase();
      let endpoint = `/api/profile/${apiType}`;

      if (existingItem?.id) endpoint += `/${existingItem.id}`;

      const result = await api.request(endpoint, {
        method: existingItem ? "PUT" : "POST",
        body: itemData,
      });

      setProfileData((prev) => {
        const newData = { ...prev };
        const item =
          result.experience || result.education || result.skill ||
          result.project || result.publication || result.award ||
          result.certification || result.language || result.volunteer_experience ||
          result.reference || result.hobby_interest || result.professional_membership ||
          result.patent || result.course_training || result.social_media_link ||
          result.key_achievement || result.conference || result.speaking_engagement ||
          result.license || result;

        if (existingItem) {
          newData[type] = [...newData[type]];
          newData[type][editingItem.index] = item;
        } else {
          newData[type] = [...newData[type], item];
        }
        return newData;
      });
      setEditingItem(null);
    } catch (error) {
      console.error("Error saving item:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to save item");
    } finally {
      setSaving(false);
    }
  };

  const handleJoinPosition = async () => {
    if (!userData?.id) return;
    try {
      const data = await api.post(`/api/users/${userData.id}/join-position`);
      setUserData(data.user);
      setError(null);
    } catch (error) {
      console.error("Error joining position:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to join position");
    }
  };

  const savePersonalInfo = async (personalData) => {
    setSaving(true);
    setError(null);
    try {
      const data = await api.put("/api/auth/me", personalData);
      setUserData(data.user);
      // Refresh the shared cache so other pages show the new details at once.
      getCurrentUser({ forceRefresh: true }).catch(() => {});
      setEditingItem(null);
      setError(null);
    } catch (error) {
      console.error("Error saving personal info:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to update personal information");
    } finally {
      setSaving(false);
    }
  };

  const saveAbout = async (aboutData) => {
    setSaving(true);
    setError(null);
    try {
      await api.post("/api/profile/sections", { section_type: "about", section_data: aboutData });
      setProfileData((prev) => ({ ...prev, about: aboutData }));
      setEditingItem(null);
      setError(null);
    } catch (error) {
      console.error("Error saving about:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to update about section");
    } finally {
      setSaving(false);
    }
  };

  const handleProfilePictureUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const allowedTypes = ["image/jpeg", "image/jpg", "image/png", "image/gif"];
    if (!allowedTypes.includes(file.type)) { setError("Please select a valid image file (JPEG, PNG, or GIF)"); return; }
    if (file.size > 5 * 1024 * 1024) { setError("File size must be less than 5MB"); return; }

    setUploadingProfilePicture(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("profile_picture", file);
      const data = await api.post("/api/profile/upload-profile-picture", formData);
      setUserData((prev) => ({ ...prev, profile_picture: data.profile_picture }));
      setError(null);
    } catch (error) {
      console.error("Error uploading profile picture:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to upload profile picture");
    } finally {
      setUploadingProfilePicture(false);
    }
  };

  const handleBannerUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const allowedTypes = ["image/jpeg", "image/jpg", "image/png", "image/gif"];
    if (!allowedTypes.includes(file.type)) { setError("Please select a valid image file (JPEG, PNG, or GIF)"); return; }
    if (file.size > 5 * 1024 * 1024) { setError("File size must be less than 5MB"); return; }

    setUploadingBanner(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("banner", file);
      const data = await api.post("/api/profile/upload-banner", formData);
      setUserData((prev) => ({ ...prev, banner: data.banner }));
      setError(null);
    } catch (error) {
      console.error("Error uploading banner:", error);
      setError(error.status === 0 ? "Network error. Please try again." : error.message || "Failed to upload banner");
    } finally {
      setUploadingBanner(false);
    }
  };

  // Sections below Skills stay collapsed until opened from the sidebar,
  // so the page stays short while everything remains one click away.
  const [openSections, setOpenSections] = useState(
    () => new Set(profileSectionTabs.slice(0, 4).map((t) => t.id))
  );

  // Sidebar tabs open (if collapsed) and scroll to the section.
  const scrollToSection = (id) => {
    setActiveTab(id);
    setOpenSections((prev) => new Set(prev).add(id));
    setTimeout(() => {
      document.getElementById(`section-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 80);
  };

  const toggleSection = (id) => {
    setOpenSections((prev) => {
      const n = new Set(prev);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  if (loading) {
    return (
      <DashboardLayout NavbarComponent={IndividualNavbar} >
        <div className="flex justify-center items-center py-8">
          <div className="animate-pulse">
            <div className="text-gray-500 mb-2">Loading profile...</div>
            <div className="w-48 h-3 bg-gray-200 rounded mb-1"></div>
            <div className="w-40 h-3 bg-gray-200 rounded"></div>
          </div>
        </div>
      </DashboardLayout>
    );
  }

  const tabContent = {
    about: <AboutSection about={profileData.about} onEdit={(about) => setEditingItem({ type: "about", data: about })} />,
    experience: <ExperienceSection experiences={profileData.experiences} onAdd={() => addItem("experiences")} onEdit={editItem} onRemove={removeItem} />,
    education: <EducationSection educations={profileData.educations} onAdd={() => addItem("educations")} onEdit={editItem} onRemove={removeItem} />,
    skills: <SkillsSection skills={profileData.skills} onAdd={() => addItem("skills")} onRemove={removeItem} />,
    projects: <ProjectsSection projects={profileData.projects} onAdd={() => addItem("projects")} onEdit={editItem} onRemove={removeItem} />,
    publications: <PublicationsSection publications={profileData.publications} onAdd={() => addItem("publications")} onEdit={editItem} onRemove={removeItem} />,
    awards: <AwardsSection awards={profileData.awards} onAdd={() => addItem("awards")} onEdit={editItem} onRemove={removeItem} />,
    certifications: <CertificationsSection certifications={profileData.certifications} onAdd={() => addItem("certifications")} onEdit={editItem} onRemove={removeItem} />,
    languages: <LanguagesSection languages={profileData.languages} onAdd={() => addItem("languages")} onRemove={removeItem} />,
    volunteer: <VolunteerSection volunteerExperiences={profileData.volunteerExperiences} onAdd={() => addItem("volunteerExperiences")} onEdit={editItem} onRemove={removeItem} />,
    references: <ReferencesSection references={profileData.references} onAdd={() => addItem("references")} onEdit={editItem} onRemove={removeItem} />,
    hobbyInterests: <HobbiesSection hobbyInterests={profileData.hobbyInterests} onAdd={() => addItem("hobbyInterests")} onRemove={removeItem} />,
    memberships: <MembershipsSection professionalMemberships={profileData.professionalMemberships} onAdd={() => addItem("professionalMemberships")} onEdit={editItem} onRemove={removeItem} />,
    patents: <PatentsSection patents={profileData.patents} onAdd={() => addItem("patents")} onEdit={editItem} onRemove={removeItem} />,
    courses: <CoursesSection courseTrainings={profileData.courseTrainings} onAdd={() => addItem("courseTrainings")} onEdit={editItem} onRemove={removeItem} />,
    social: <SocialSection socialMediaLinks={profileData.socialMediaLinks} onAdd={() => addItem("socialMediaLinks")} onEdit={editItem} onRemove={removeItem} />,
    achievements: <AchievementsSection keyAchievements={profileData.keyAchievements} onAdd={() => addItem("keyAchievements")} onEdit={editItem} onRemove={removeItem} />,
    conferences: <ConferencesSection conferences={profileData.conferences} onAdd={() => addItem("conferences")} onEdit={editItem} onRemove={removeItem} />,
    speaking: <SpeakingSection speakingEngagements={profileData.speakingEngagements} onAdd={() => addItem("speakingEngagements")} onEdit={editItem} onRemove={removeItem} />,
    licenses: <LicensesSection licenses={profileData.licenses} onAdd={() => addItem("licenses")} onEdit={editItem} onRemove={removeItem} />,
  };

  return (
    <DashboardLayout NavbarComponent={IndividualNavbar} >
      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg">
          <div className="flex items-center justify-between">
            <span>{error}</span>
            <button onClick={() => setError(null)} className="text-red-700 hover:text-red-900">×</button>
          </div>
        </div>
      )}

      <ProfileBanner userData={userData} onBannerUpload={handleBannerUpload} uploadingBanner={uploadingBanner} />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-1">
          <ProfileSidebar
            userData={userData}
            profileData={profileData}
            onProfilePictureUpload={handleProfilePictureUpload}
            uploadingProfilePicture={uploadingProfilePicture}
            onEditProfile={() =>
              setEditingItem({
                type: "personal",
                data: { name: userData?.name || "", headline: userData?.headline || "", email: userData?.email || "", phone: userData?.phone || "", location: userData?.location || "", website: userData?.website || "", linkedin: userData?.linkedin || "" },
              })
            }
            onJoinPosition={handleJoinPosition}
          />

          <ProfileTabs
            activeTab={activeTab}
            onTabChange={scrollToSection}
          />
        </div>

        <div className="lg:col-span-3 p-4 space-y-6">
          {profileSectionTabs.map((t) => {
            if (!openSections.has(t.id)) {
              const Icon = profileSectionIcons[t.icon];
              return (
                <div key={t.id} id={`section-${t.id}`} className="scroll-mt-4">
                  <button
                    onClick={() => toggleSection(t.id)}
                    className="w-full bg-white border border-gray-200 rounded-lg px-4 py-3 flex items-center gap-3 hover:border-blue-300 hover:shadow-sm transition-all text-left"
                  >
                    {Icon && <Icon size={16} className="text-gray-400 shrink-0" />}
                    <span className="flex-1 text-sm font-semibold text-gray-700">{t.label}</span>
                    <FiChevronDown size={16} className="text-gray-400 shrink-0" />
                  </button>
                </div>
              );
            }
            return (
              <div key={t.id} id={`section-${t.id}`} className="scroll-mt-4">
                {tabContent[t.id]}
              </div>
            );
          })}
        </div>
      </div>

      {editingItem && editingItem.type !== "about" && editingItem.type !== "personal" && (
        <ItemModal isOpen={true} onClose={() => setEditingItem(null)} itemType={editingItem.type} itemData={editingItem.data} onSave={saveItem} saving={saving} />
      )}

      <PersonalInfoModal
        isOpen={!!(editingItem && editingItem.type === "personal")}
        onClose={() => setEditingItem(null)}
        data={editingItem?.data}
        onSave={savePersonalInfo}
        saving={saving}
      />

      <AboutModal
        isOpen={!!(editingItem && editingItem.type === "about")}
        onClose={() => setEditingItem(null)}
        data={editingItem?.data}
        onSave={saveAbout}
        saving={saving}
      />

      <Modal isOpen={!!showDeleteConfirm} onClose={() => setShowDeleteConfirm(null)}>
        <h2 className="text-xl font-bold text-gray-900 mb-4">Delete Item</h2>
        <p className="text-gray-600 mb-6">Are you sure you want to delete this item? This action cannot be undone.</p>
        <div className="flex gap-3 justify-end">
          <button onClick={() => setShowDeleteConfirm(null)} className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50">Cancel</button>
          <button onClick={confirmDelete} className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700">Delete</button>
        </div>
      </Modal>
    </DashboardLayout>
  );
}
